"""AI progress intelligence.

It reads records the member already keeps (attendance, logged exercises, nutrition and water logs, and, when allowed, body measurements and
recovery notes) and writes a short plain-language summary. The rules below always run and always produce the findings. If Gemini is configured
it may rewrite the summary in friendlier words, but it is given only the finished numbers, never names, photos or free text, and its answer is
checked before use. When it is not available, the rule-written summary is used and the record says so.

It never: reads progress photos, estimates body fat, predicts how a body will change, diagnoses, or recommends medicines or supplements.
"""
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.attendance import services as attendance
from apps.core.exceptions import ServiceError
from apps.core.utils import today
from apps.wellness import services as wellness

from . import gemini
from .models import ProgressInsight

MIN_DAYS, MAX_DAYS, MAX_PER_DAY, MIN_RECORDS = 7, 90, 10, 3

LIMITATIONS = [
    'This describes the records that were entered. Missing days are not assumed to be bad days.',
    'It does not use progress photos, and it cannot judge body fat, health or injury.',
    'It is general fitness guidance, not medical advice. A trainer reviews it before it is relied on.',
]


def _f(v):
    return float(v) if v is not None else None


def collect(client, start, end, include_private):
    """The facts, as plain numbers. This dict is also the only thing Gemini ever sees."""
    from apps.workouts.models import BodyMeasurement, RecoveryRecord, WorkoutProgress
    days = (end - start).days + 1
    prev_start, prev_end = start - timedelta(days=days), start - timedelta(days=1)

    def visit_days(a, b):
        from apps.attendance.models import AttendanceEvent
        return {timezone.localtime(e.checked_in_at).date() for e in AttendanceEvent.objects.filter(member=client, checked_in_at__date__gte=a, checked_in_at__date__lte=b)}

    def train(a, b):
        rows = WorkoutProgress.objects.filter(client=client, logged_on__gte=a, logged_on__lte=b)
        return {'days': len({r.logged_on for r in rows}), 'sets': sum(r.sets_done or 0 for r in rows), 'rows': len(rows)}

    cur_visits, prev_visits = visit_days(start, end), visit_days(prev_start, prev_end)
    t, pt = train(start, end), train(prev_start, prev_end)
    meal_days = {d['date'] for d in (wellness.day_summary(client, start + timedelta(days=i)) for i in range(days)) if d['meals_logged']}
    nut = [wellness.day_summary(client, start + timedelta(days=i)) for i in range(days)]
    adh = [d['meal_adherence'] for d in nut if d['meal_adherence'] is not None]
    water_days = [d for d in nut if d['water_ml'] > 0]
    facts = {'days': days, 'goal': client.goal, 'visits': len(cur_visits), 'visits_prev': len(prev_visits), 'workout_days': t['days'], 'workout_days_prev': pt['days'],
             'sets': t['sets'], 'sets_prev': pt['sets'], 'meal_days': len(meal_days), 'meal_adherence': round(sum(adh) / len(adh)) if adh else None,
             'water_days': len(water_days), 'water_goal_met_days': sum(1 for d in nut if d['water_percent'] >= 100),
             'avg_water_percent': round(sum(d['water_percent'] for d in water_days) / len(water_days)) if water_days else None}
    records = {'attendance_days': len(cur_visits), 'workout_days': t['days'], 'meal_days': len(meal_days), 'water_days': len(water_days), 'measurements': 0, 'recovery_days': 0}
    if include_private:
        m = list(BodyMeasurement.objects.filter(client=client, measured_on__gte=start, measured_on__lte=end).order_by('measured_on'))
        w = [x for x in m if x.weight_kg is not None]
        if len(w) >= 2 and (w[-1].measured_on - w[0].measured_on).days >= 7:
            facts['weight_change_kg'] = round(_f(w[-1].weight_kg) - _f(w[0].weight_kg), 1)
        wa = [x for x in m if x.waist_cm is not None]
        if len(wa) >= 2 and (wa[-1].measured_on - wa[0].measured_on).days >= 7:
            facts['waist_change_cm'] = round(_f(wa[-1].waist_cm) - _f(wa[0].waist_cm), 1)
        rec = list(RecoveryRecord.objects.filter(client=client, recorded_on__gte=start, recorded_on__lte=end))
        if rec:
            facts['avg_sleep_h'] = round(sum(_f(r.sleep_hours) for r in rec) / len(rec), 1)
            facts['avg_soreness'] = round(sum(r.soreness for r in rec) / len(rec), 1)
        records.update(measurements=len(m), recovery_days=len(rec))
    return facts, records


def _pct_change(cur, prev):
    return None if not prev else round(100 * (cur - prev) / prev)


def findings_from(f):
    out, tips = [], []
    # Attendance
    v, pv = f['visits'], f['visits_prev']
    wk = round(v / (f['days'] / 7), 1)
    if v == 0:
        out.append({'area': 'Attendance', 'tone': 'watch', 'text': 'No gym check-ins were recorded in this period.'})
        tips.append('Pick two fixed days this week and book them in. Small, regular visits matter more than rare long ones.')
    else:
        ch = _pct_change(v, pv)
        cmp_ = '' if ch is None else (f', up from {pv} in the period before' if v > pv else f', down from {pv} in the period before' if v < pv else ', the same as the period before')
        out.append({'area': 'Attendance', 'tone': 'good' if wk >= 3 else 'neutral' if wk >= 2 else 'watch', 'text': f'{v} visit days, about {wk} a week{cmp_}.'})
        if wk < 2:
            tips.append('Visits are under twice a week. If that is not your plan, ask your trainer for a schedule that fits your week.')
    # Training
    if f['workout_days'] or f['workout_days_prev']:
        d, pd = f['workout_days'], f['workout_days_prev']
        tone = 'good' if d >= pd and d > 0 else 'watch' if d < pd else 'neutral'
        out.append({'area': 'Training', 'tone': tone, 'text': f'Exercises logged on {d} days ({f["sets"]} sets), against {pd} days ({f["sets_prev"]} sets) in the period before.'})
        if d < pd:
            tips.append('Fewer training days were logged than before. Check that you are logging every session, and tell your trainer if something got in the way.')
    else:
        out.append({'area': 'Training', 'tone': 'neutral', 'text': 'No exercise logs were found. Logging sets after each session gives your trainer something to adjust your plan with.'})
    if f['visits'] >= 4 and f['workout_days'] == 0:
        tips.append('You checked in but logged no exercises. Logging takes a minute and makes this summary more useful.')
    # Nutrition and water
    if f['meal_days']:
        a = f['meal_adherence']
        out.append({'area': 'Meals', 'tone': 'neutral' if a is None else 'good' if a >= 70 else 'watch', 'text': f'Meals logged on {f["meal_days"]} of {f["days"]} days' + (f'; about {a}% of planned meals were logged.' if a is not None else '.') + ' Calories and nutrients are your own estimates.'})
        if f['meal_days'] < f['days'] / 2:
            tips.append('Meals were logged on fewer than half the days, so the food picture is incomplete. Logging the main meals is enough.')
    else:
        out.append({'area': 'Meals', 'tone': 'neutral', 'text': 'No meals were logged, so nothing can be said about food in this period.'})
    if f['water_days']:
        out.append({'area': 'Water', 'tone': 'good' if f['water_goal_met_days'] >= f['water_days'] / 2 else 'neutral', 'text': f'Water logged on {f["water_days"]} days; the daily goal was reached on {f["water_goal_met_days"]}.'})
    # Measurements and recovery (only when allowed)
    if 'weight_change_kg' in f:
        ch, goal = f['weight_change_kg'], f['goal']
        want = {'weight_loss': -1, 'muscle_building': 1}.get(goal)
        tone = 'neutral' if want is None or abs(ch) < 0.3 else 'good' if ch * want > 0 else 'watch'
        out.append({'area': 'Weight', 'tone': tone, 'text': f'Weight changed by {ch:+.1f} kg between the first and last measurement' + ('.' if want is None else (', in the direction of your goal.' if tone == 'good' else '.' if tone == 'neutral' else ', which is the other way from your goal.'))})
        if tone == 'watch':
            tips.append('Weight moves day to day with water and food timing. Look at the trend over several weeks and talk it through with your trainer before changing anything.')
    if 'waist_change_cm' in f:
        out.append({'area': 'Waist', 'tone': 'neutral', 'text': f'Waist changed by {f["waist_change_cm"]:+.1f} cm over the period.'})
    if 'avg_sleep_h' in f:
        low = f['avg_sleep_h'] < 6.5
        out.append({'area': 'Recovery', 'tone': 'watch' if low or f['avg_soreness'] >= 4 else 'good', 'text': f'Average sleep {f["avg_sleep_h"]} hours and soreness {f["avg_soreness"]} out of 5.'})
        if low:
            tips.append('Average sleep was under 6.5 hours. Adults are generally advised 7 to 9. Better sleep usually helps recovery. If tiredness or soreness is severe or lasting, see a doctor.')
        if f['avg_soreness'] >= 4:
            tips.append('Soreness has been high. Consider an easier session or extra rest, and tell your trainer.')
    return out, tips


def summary_from(f, findings):
    good = [x['area'].lower() for x in findings if x['tone'] == 'good']
    watch = [x['area'].lower() for x in findings if x['tone'] == 'watch']
    s = f'Over the last {f["days"]} days you had {f["visits"]} gym visit days and logged exercises on {f["workout_days"]} days.'
    if good:
        s += f' Going well: {", ".join(good)}.'
    if watch:
        s += f' Worth a look: {", ".join(watch)}.'
    if not good and not watch:
        s += ' There is not enough variation in the records to point to a clear strength or concern.'
    return s


def gemini_summary(facts, findings):
    """Ask Gemini only to reword the finished findings. Anything odd and the rule-written summary is used instead."""
    system = ('You rewrite a gym member progress summary in two or three friendly sentences. Use only the findings given. Do not add numbers, '
              'diagnoses, predictions, medical advice, supplements or body-fat statements. Reply as JSON: {"summary": "..."}.')
    out = gemini.generate_json(system, 'Findings: ' + '; '.join(f'{x["area"]}: {x["text"]}' for x in findings))
    text = str(out.get('summary', '')).strip() if isinstance(out, dict) else ''
    banned = ('diagnos', 'medicine', 'supplement', 'body fat', 'body-fat', 'you will lose', 'you will gain', 'guarantee')
    if not 20 <= len(text) <= 700 or any(b in text.lower() for b in banned):
        raise gemini.GeminiUnavailable('Rejected an unsuitable summary.')
    return text


@transaction.atomic
def generate(client, requested_by, days=30, include_private=False):
    if not MIN_DAYS <= days <= MAX_DAYS:
        raise ServiceError(f'Choose a period between {MIN_DAYS} and {MAX_DAYS} days.')
    if ProgressInsight.objects.filter(client=client, created_at__date=today()).count() >= MAX_PER_DAY:
        raise ServiceError('You have reached today\'s limit for progress summaries. Try again tomorrow.', 429)
    end = today()
    start = end - timedelta(days=days - 1)
    facts, records = collect(client, start, end, include_private)
    if sum(records.values()) < MIN_RECORDS:
        raise ServiceError(f'There are only {sum(records.values())} records in this period, which is too few for a useful summary. Log a few more sessions or meals and try again.', 409)
    findings, tips = findings_from(facts)
    summary, provider = summary_from(facts, findings), 'rules'
    try:
        summary, provider = gemini_summary(facts, findings), 'gemini'
    except gemini.GeminiUnavailable:
        pass
    lim = list(LIMITATIONS)
    if not include_private:
        lim.append('Body measurements and recovery notes were not used.')
    if provider == 'rules':
        lim.append('Written by fixed rules, not by a language model.')
    return ProgressInsight.objects.create(client=client, requested_by=requested_by, period_start=start, period_end=end, provider=provider, summary=summary,
                                          findings=findings, suggestions=tips, source_records=records, limitations=lim, includes_private=include_private)
