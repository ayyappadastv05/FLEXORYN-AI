import io
import random
from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.core.utils import today
from apps.maintenance import ml
from apps.maintenance.models import Complaint, FaultReport, MaintenanceRiskAssessment
from apps.maintenance.risk import assess_equipment

from .factories import make_equipment

pytestmark = pytest.mark.django_db


def synthetic(signal, n=480, machines=15, seed=7):
    """Rows of FEATURES spread over ~500 days. With `signal`, faults really do follow complaints; without, outcomes are coin flips."""
    rnd = random.Random(seed)
    start = today() - timedelta(days=560)
    X, y, when = [], [], []
    for i in range(n):
        complaints = rnd.choice([0, 0, 0, 1, 2, 3])
        row = [round(rnd.uniform(0, 8), 1), rnd.randint(0, 3000), complaints, rnd.choice([0, 0, 1]), rnd.randint(0, 700), rnd.randint(0, 365)]
        p = min(0.1 + 0.25 * complaints, 0.9) if signal else 0.3
        X.append(row)
        y.append(1 if rnd.random() < p else 0)
        when.append(start + timedelta(days=int(i * 500 / n)))
    return X, y, when, machines


def test_refuses_when_there_is_too_little_history(tmp_path, settings):
    settings.ML_MODEL_DIR = tmp_path
    X, y, when, m = synthetic(True, n=40, machines=3)
    r = ml.train(dataset=(X, y, when, m))
    assert r.status == 'refused' and any('labelled snapshots' in x for x in r.reasons) and any('machine' in x for x in r.reasons)
    assert not list(tmp_path.iterdir())          # nothing saved


def test_refuses_with_one_sided_outcomes(tmp_path, settings):
    settings.ML_MODEL_DIR = tmp_path
    X, y, when, m = synthetic(True)
    r = ml.train(dataset=(X, [0] * len(y), when, m))
    assert r.status == 'refused' and any('followed by a confirmed fault' in x for x in r.reasons)


def test_refuses_when_outcomes_are_random(tmp_path, settings):
    settings.ML_MODEL_DIR = tmp_path
    r = ml.train(dataset=synthetic(False), save=True)
    assert r.status == 'refused' and any('too low' in x for x in r.reasons), r.as_dict()
    assert not list(tmp_path.iterdir())


def test_trains_and_saves_only_when_history_has_real_signal(tmp_path, settings):
    settings.ML_MODEL_DIR = tmp_path
    r = ml.train(dataset=synthetic(True))
    assert r.status == 'trained', r.as_dict()
    assert r.metrics['test_auc'] >= 0.7 and r.metrics['standardised_coefficients']['complaints_90d'] > 0
    assert (tmp_path / 'risk_model.joblib').exists() and (tmp_path / 'risk_model.json').exists()


def test_holdout_is_later_than_training_data(tmp_path, settings):
    settings.ML_MODEL_DIR = tmp_path
    r = ml.train(dataset=synthetic(True), save=False)
    X, y, when, m = synthetic(True)
    assert r.metrics['train_rows'] + r.metrics['test_rows'] < len(y)   # a gap is left so labels cannot overlap
    assert r.metrics['holdout_starts'] > min(when).isoformat()


def test_features_never_look_into_the_future():
    tm = make_equipment(installed_on=today() - timedelta(days=800))
    c = Complaint.objects.create(equipment=tm, reporter_role='client', description='noise')
    Complaint.objects.filter(pk=c.pk).update(created_at=timezone.now() - timedelta(days=10))
    data = ml._load()
    before = ml._features_at(tm, today() - timedelta(days=20), data)
    after = ml._features_at(tm, today(), data)
    assert before[ml.FEATURES.index('complaints_90d')] == 0 and after[ml.FEATURES.index('complaints_90d')] == 1


def test_dataset_labels_come_from_staff_confirmed_faults_only():
    tm = make_equipment(installed_on=today() - timedelta(days=900))
    for n, status in enumerate(('confirmed', 'pending', 'rejected')):
        f = FaultReport.objects.create(equipment=tm, description='x', confirmation_status=status)
        FaultReport.objects.filter(pk=f.pk).update(created_at=timezone.now() - timedelta(days=100 + n))
    c = Complaint.objects.create(equipment=tm, reporter_role='client', description='x')
    Complaint.objects.filter(pk=c.pk).update(created_at=timezone.now() - timedelta(days=200))
    X, y, when, machines = ml.build_dataset()
    assert machines == 1 and sum(y) >= 1 and sum(y) <= 3   # only the one confirmed fault produces positive labels (30-day horizon / 14-day step)


def test_command_refuses_on_a_new_gym_and_keeps_rules(tmp_path, settings):
    settings.ML_MODEL_DIR = tmp_path
    tm = make_equipment()
    assess_equipment(tm)
    out = StringIO()
    call_command('train_risk_model', stdout=out)
    assert 'No model was trained' in out.getvalue() and 'rules-v1' in out.getvalue()
    assert MaintenanceRiskAssessment.objects.get(equipment=tm).ml_score is None


def test_score_now_only_adds_experimental_score(tmp_path, settings):
    settings.ML_MODEL_DIR = tmp_path
    assert ml.train(dataset=synthetic(True)).status == 'trained'
    tm = make_equipment(installed_on=today() - timedelta(days=500))
    a = assess_equipment(tm)
    score, level, factors = a.score, a.level, a.factors
    assert ml.score_now() == 1
    a.refresh_from_db()
    assert a.ml_score is not None and 0 <= a.ml_score <= 1 and (a.score, a.level, a.factors) == (score, level, factors)
