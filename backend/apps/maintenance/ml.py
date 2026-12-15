"""Optional trained model for equipment risk. Experimental, gated, and never in charge.

The official risk score and level always come from the transparent rules in risk.py. This module can additionally
train a small logistic regression that estimates the chance of a staff-confirmed fault in the next 30 days, using
snapshots rebuilt from the gym's own history. It refuses to train unless there is enough real, varied history,
and it refuses to publish unless it beats a no-skill baseline on a later, unseen period. When it does publish,
the result is stored in `ml_score` next to the rules score, labelled experimental, and changes nothing else.
"""
import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from django.conf import settings
from django.db.models import Sum
from django.utils import timezone

from apps.equipment.models import Equipment, EquipmentInspection, EquipmentUsage
from .models import Complaint, FaultReport, MaintenanceRiskAssessment, MaintenanceTask

FEATURES = ['age_years', 'usage_30d_minutes', 'complaints_90d', 'confirmed_faults_180d', 'days_since_service', 'days_since_inspection']
HORIZON_DAYS = 30
STEP_DAYS = 14
CONFIRMED = ('confirmed', 'modified')


@dataclass
class Gate:
    min_samples: int = 200
    min_positive: int = 30
    min_negative: int = 30
    min_machines: int = 12
    min_holdout_each_class: int = 10
    min_auc: float = 0.70
    holdout_fraction: float = 0.3


@dataclass
class Result:
    status: str                      # 'trained' or 'refused'
    reasons: list = field(default_factory=list)
    metrics: dict = field(default_factory=dict)
    model_path: str = ''

    def as_dict(self):
        return {'status': self.status, 'reasons': self.reasons, 'metrics': self.metrics, 'model_path': self.model_path}


def model_dir():
    p = Path(getattr(settings, 'ML_MODEL_DIR', Path(settings.BASE_DIR) / 'ml_models'))
    p.mkdir(parents=True, exist_ok=True)
    return p


def _features_at(eq, t, data):
    """Everything here uses only records that existed on or before `t`, so there is no peeking at the future."""
    age = max((t - eq.installed_on).days / 365.25, 0) if eq.installed_on else 0
    usage = sum(m for d, m in data['usage'].get(eq.pk, []) if t - timedelta(days=30) < d <= t)
    complaints = sum(1 for d in data['complaints'].get(eq.pk, []) if t - timedelta(days=90) < d <= t)
    faults = sum(1 for d in data['faults'].get(eq.pk, []) if t - timedelta(days=180) < d <= t)
    done = [d for d in data['service'].get(eq.pk, []) if d <= t]
    insp = [d for d in data['inspections'].get(eq.pk, []) if d <= t]
    return [round(age, 2), usage, complaints, faults, min((t - max(done)).days, 730) if done else 730, min((t - max(insp)).days, 365) if insp else 365]


def _load():
    def group(rows):
        out = {}
        for k, v in rows:
            out.setdefault(k, []).append(v)
        return out
    return {
        'usage': group((u.equipment_id, (u.used_on, u.minutes)) for u in EquipmentUsage.objects.only('equipment_id', 'used_on', 'minutes')),
        'complaints': group((c.equipment_id, timezone.localtime(c.created_at).date()) for c in Complaint.objects.only('equipment_id', 'created_at')),
        'faults': group((f.equipment_id, timezone.localtime(f.created_at).date()) for f in FaultReport.objects.filter(confirmation_status__in=CONFIRMED).only('equipment_id', 'created_at')),
        'service': group((t.equipment_id, timezone.localtime(t.completed_at).date()) for t in MaintenanceTask.objects.filter(status='completed', completed_at__isnull=False).only('equipment_id', 'completed_at')),
        'inspections': group((i.equipment_id, timezone.localtime(i.inspected_at).date()) for i in EquipmentInspection.objects.only('equipment_id', 'inspected_at')),
    }


def build_dataset(today=None):
    """Snapshots every two weeks per machine. Label = staff confirmed a fault in the following 30 days."""
    today = today or timezone.localdate()
    data = _load()
    starts = [min(dates) for group in (data['complaints'], data['faults']) for dates in group.values()] + [d for rows in data['usage'].values() for d, _ in rows]
    if not starts:
        return [], [], [], 0
    first = min(starts)
    last = today - timedelta(days=HORIZON_DAYS)
    X, y, when, machines = [], [], [], set()
    for eq in Equipment.objects.exclude(status='retired'):
        t = first + timedelta(days=30)
        while t <= last:
            if eq.installed_on is None or eq.installed_on <= t:
                X.append(_features_at(eq, t, data))
                y.append(1 if any(t < d <= t + timedelta(days=HORIZON_DAYS) for d in data['faults'].get(eq.pk, [])) else 0)
                when.append(t)
                machines.add(eq.pk)
            t += timedelta(days=STEP_DAYS)
    return X, y, when, len(machines)


def check_data(y, machines, gate):
    reasons = []
    pos, neg = sum(y), len(y) - sum(y)
    if len(y) < gate.min_samples:
        reasons.append(f'Only {len(y)} labelled snapshots; at least {gate.min_samples} are needed.')
    if pos < gate.min_positive:
        reasons.append(f'Only {pos} snapshots were followed by a confirmed fault; at least {gate.min_positive} are needed.')
    if neg < gate.min_negative:
        reasons.append(f'Only {neg} snapshots were followed by no fault; at least {gate.min_negative} are needed.')
    if machines < gate.min_machines:
        reasons.append(f'History covers {machines} machine(s); at least {gate.min_machines} are needed so the model is not memorising one or two machines.')
    return reasons


def train(gate=None, today=None, save=True, dataset=None):
    gate = gate or Gate()
    X, y, when, machines = dataset or build_dataset(today)
    reasons = check_data(y, machines, gate)
    if reasons:
        return Result('refused', reasons, {'samples': len(y), 'positives': sum(y), 'machines': machines})
    try:
        import numpy as np
        from sklearn.linear_model import LogisticRegression
        from sklearn.metrics import brier_score_loss, roc_auc_score
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
    except ImportError:
        return Result('refused', ['scikit-learn is not installed, so no model was trained. The rule-based score is unaffected.'])

    order = sorted(range(len(y)), key=lambda i: when[i])
    cut = int(len(order) * (1 - gate.holdout_fraction))
    cutoff_date = when[order[cut]]
    # Train strictly before the cutoff and test strictly after it, leaving a gap so labels cannot overlap.
    tr = [i for i in order if when[i] < cutoff_date - timedelta(days=HORIZON_DAYS)]
    te = [i for i in order if when[i] >= cutoff_date]
    Xtr, ytr = np.array([X[i] for i in tr], dtype=float), np.array([y[i] for i in tr])
    Xte, yte = np.array([X[i] for i in te], dtype=float), np.array([y[i] for i in te])
    if len(set(ytr)) < 2:
        return Result('refused', ['The training period contains only one outcome, so nothing can be learned from it.'])
    if min(int(yte.sum()), int(len(yte) - yte.sum())) < gate.min_holdout_each_class:
        return Result('refused', [f'The unseen test period needs at least {gate.min_holdout_each_class} snapshots of each outcome to judge accuracy honestly; it has {int(yte.sum())} with a fault and {int(len(yte) - yte.sum())} without.'],
                      {'samples': len(y), 'positives': sum(y), 'machines': machines})

    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, class_weight='balanced'))
    model.fit(Xtr, ytr)
    proba = model.predict_proba(Xte)[:, 1]
    auc = float(roc_auc_score(yte, proba))
    prevalence = float(ytr.mean())
    brier = float(brier_score_loss(yte, proba))
    baseline_brier = float(brier_score_loss(yte, np.full(len(yte), prevalence)))
    metrics = {'samples': len(y), 'positives': int(sum(y)), 'machines': machines, 'train_rows': len(tr), 'test_rows': len(te), 'test_auc': round(auc, 3),
               'test_brier': round(brier, 3), 'baseline_brier': round(baseline_brier, 3), 'holdout_starts': cutoff_date.isoformat(), 'features': FEATURES}
    fails = []
    if auc < gate.min_auc:
        fails.append(f'Accuracy on the unseen period was too low (AUC {auc:.2f}, needs {gate.min_auc:.2f}).')
    # class_weight='balanced' distorts probabilities, so the calibration check uses the rescaled output only for ranking
    # and is reported rather than gated; the ranking gate (AUC) is the one that decides.
    if fails:
        return Result('refused', fails, metrics)
    coefs = dict(zip(FEATURES, (float(c) for c in model[-1].coef_[0])))
    metrics['standardised_coefficients'] = {k: round(v, 3) for k, v in coefs.items()}
    path = ''
    if save:
        import joblib
        p = model_dir()
        joblib.dump(model, p / 'risk_model.joblib')
        meta = {**metrics, 'trained_at': timezone.now().isoformat(), 'gate': gate.__dict__, 'horizon_days': HORIZON_DAYS}
        (p / 'risk_model.json').write_text(json.dumps(meta, indent=2))
        path = str(p / 'risk_model.joblib')
    return Result('trained', [], metrics, path)


def score_now(model=None):
    """Attach the experimental score to each machine's latest assessment. Never touches score, level or factors."""
    if model is None:
        import joblib
        model = joblib.load(model_dir() / 'risk_model.joblib')
    data, today, done = _load(), timezone.localdate(), 0
    for eq in Equipment.objects.exclude(status='retired'):
        latest = eq.risk_assessments.first()
        if latest is None:
            continue
        p = float(model.predict_proba([_features_at(eq, today, data)])[0][1])
        latest.ml_score = round(p, 3)
        latest.save(update_fields=['ml_score'])
        done += 1
    return done
