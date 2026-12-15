"""Nutrition and hydration summaries. Every figure is an estimate built from what the member typed, and is labelled that way on screen."""
import io
from datetime import timedelta
from decimal import Decimal

from django.core.files.base import ContentFile
from django.db.models import Sum
from django.utils import timezone
from PIL import Image, ImageOps

from apps.core.exceptions import ServiceError
from apps.core.utils import today

from .models import HydrationLog, MealLog, NutritionPlan, ProgressPhoto

DEFAULT_WATER_GOAL_ML = 2500
MAX_DAILY_WATER_ML = 10000

# Rough values per typical serving so a member can fill a meal quickly. They are approximate, and the member can always overwrite them.
FOODS = [
    ('Idli (2 pieces)', 120, 4, 24, 0.5), ('Plain dosa (1)', 170, 4, 30, 4), ('Masala dosa (1)', 290, 6, 40, 11), ('Upma (1 cup)', 230, 6, 35, 8),
    ('Pongal (1 cup)', 240, 7, 36, 7), ('Chapati (1)', 100, 3, 18, 2), ('Steamed rice (1 cup)', 205, 4, 45, 0.5), ('Dal (1 cup)', 180, 11, 28, 3),
    ('Sambar (1 cup)', 140, 7, 22, 3), ('Rasam (1 cup)', 60, 2, 10, 1), ('Curd (1 cup)', 150, 8, 12, 8), ('Paneer curry (1 cup)', 330, 15, 9, 27),
    ('Chicken curry (1 cup)', 280, 25, 6, 16), ('Grilled chicken breast (100 g)', 165, 31, 0, 4), ('Egg, boiled (1)', 78, 6, 0.6, 5), ('Omelette (2 eggs)', 190, 13, 1, 15),
    ('Fish curry (1 cup)', 250, 22, 5, 15), ('Vegetable pulao (1 cup)', 250, 5, 40, 8), ('Sprouts salad (1 cup)', 120, 9, 20, 1), ('Banana (1)', 105, 1, 27, 0.4),
    ('Apple (1)', 95, 0.5, 25, 0.3), ('Peanuts (30 g)', 170, 7, 5, 14), ('Almonds (30 g)', 175, 6, 6, 15), ('Milk (1 glass)', 125, 8, 12, 5),
    ('Whey protein (1 scoop)', 120, 24, 3, 1.5), ('Oats with milk (1 bowl)', 250, 10, 38, 6), ('Poha (1 cup)', 250, 5, 45, 6), ('Buttermilk (1 glass)', 40, 2, 5, 1),
]


def search_foods(q=''):
    q = (q or '').strip().lower()
    return [{'name': n, 'calories': c, 'protein_g': p, 'carbs_g': cb, 'fat_g': f, 'estimate': True} for n, c, p, cb, f in FOODS if q in n.lower()][:20]


def clean_photo(file):
    """Re-encode a progress photo: rotate it the right way up, then drop all metadata (GPS position, device, time) before it is stored."""
    file.seek(0)
    img = ImageOps.exif_transpose(Image.open(file))
    img.thumbnail((2000, 2000))
    if img.mode not in ('RGB', 'L'):
        img = img.convert('RGB')
    buf = io.BytesIO()
    img.save(buf, format='JPEG', quality=88)
    return ContentFile(buf.getvalue(), name='photo.jpg')


def save_photo(client, file, photo_type, captured_on, note=''):
    if captured_on > today():
        raise ServiceError('The photo date cannot be in the future.')
    return ProgressPhoto.objects.create(client=client, image=clean_photo(file), photo_type=photo_type, captured_on=captured_on, note=note)


def can_see_photos(user, client):
    """Owner always. An assigned trainer only while the member has consented. Nobody else, administrators included."""
    if user.role == 'client':
        return client.user_id == user.pk
    if user.role == 'trainer':
        return client.share_photos and client.assigned_trainer is not None and client.assigned_trainer.user_id == user.pk
    return False


def photo_timeline(client, with_measurements):
    """Photos grouped by month. When measurements may be shown, each photo carries the nearest weight and waist within a week."""
    from apps.workouts.models import BodyMeasurement
    meas = list(BodyMeasurement.objects.filter(client=client).order_by('measured_on')) if with_measurements else []
    months = {}
    for p in ProgressPhoto.objects.filter(client=client).order_by('-captured_on', '-id'):
        near = min(meas, key=lambda m: abs((m.measured_on - p.captured_on).days), default=None)
        ctx = None
        if near and abs((near.measured_on - p.captured_on).days) <= 7:
            ctx = {'measured_on': near.measured_on, 'weight_kg': near.weight_kg, 'waist_cm': near.waist_cm}
        months.setdefault(p.captured_on.strftime('%Y-%m'), []).append((p, ctx))
    return months


# ---------- nutrition -------------------------------------------------------------------------------------------------

def plan_for(client, day=None):
    day = day or today()
    return NutritionPlan.objects.filter(client=client, is_active=True, start_date__lte=day).exclude(end_date__lt=day).prefetch_related('items', 'supplements').first()


def water_goal(client, day=None):
    p = plan_for(client, day)
    return p.water_goal_ml if p else DEFAULT_WATER_GOAL_ML


def add_water(client, amount_ml, when=None):
    when = when or timezone.now()
    day = timezone.localtime(when).date()
    total = HydrationLog.objects.filter(client=client, logged_on=day).aggregate(s=Sum('amount_ml'))['s'] or 0
    if total + amount_ml > MAX_DAILY_WATER_ML:
        raise ServiceError(f'That would be more than {MAX_DAILY_WATER_ML // 1000} litres today. Please check the amount.')
    return HydrationLog.objects.create(client=client, logged_on=day, logged_at=when, amount_ml=amount_ml)


def _num(v):
    return float(v) if v is not None else 0.0


def day_summary(client, day=None):
    """One day. Meal adherence is meal slots logged out of slots scheduled. Water is the share of the goal. They are reported separately on purpose."""
    day = day or today()
    plan = plan_for(client, day)
    logs = list(MealLog.objects.filter(client=client, logged_on=day))
    scheduled = sorted({i.slot for i in plan.items.all()}) if plan else []
    logged_slots = {m.slot for m in logs}
    water = HydrationLog.objects.filter(client=client, logged_on=day).aggregate(s=Sum('amount_ml'))['s'] or 0
    goal = plan.water_goal_ml if plan else DEFAULT_WATER_GOAL_ML
    return {'date': day, 'meals_logged': len(logs), 'meals_without_numbers': sum(1 for m in logs if m.calories is None),
            'calories': sum(m.calories or 0 for m in logs), 'protein_g': round(sum(_num(m.protein_g) for m in logs), 1),
            'carbs_g': round(sum(_num(m.carbs_g) for m in logs), 1), 'fat_g': round(sum(_num(m.fat_g) for m in logs), 1),
            'calorie_target': plan.calorie_target if plan else None, 'slots_scheduled': scheduled, 'slots_logged': sorted(logged_slots & set(scheduled)),
            'meal_adherence': round(100 * len(logged_slots & set(scheduled)) / len(scheduled)) if scheduled else None,
            'water_ml': water, 'water_goal_ml': goal, 'water_percent': min(100, round(100 * water / goal))}


def period_summary(client, days=7):
    rows = [day_summary(client, today() - timedelta(days=i)) for i in range(days - 1, -1, -1)]
    meal = [r['meal_adherence'] for r in rows if r['meal_adherence'] is not None]
    return {'days': rows, 'avg_meal_adherence': round(sum(meal) / len(meal)) if meal else None, 'avg_water_percent': round(sum(r['water_percent'] for r in rows) / len(rows)),
            'avg_calories': round(sum(r['calories'] for r in rows if r['meals_logged']) / max(1, sum(1 for r in rows if r['meals_logged']))) if any(r['meals_logged'] for r in rows) else None,
            'days_with_meals': sum(1 for r in rows if r['meals_logged']), 'days_water_goal_met': sum(1 for r in rows if r['water_percent'] >= 100)}


def send_wellness_reminders():
    """Run daily in the evening. Members with an active plan who have logged no water or meals today get one gentle reminder, if their notification settings allow it."""
    from apps.notifications.services import notify
    sent = 0
    for plan in NutritionPlan.objects.filter(is_active=True, start_date__lte=today()).exclude(end_date__lt=today()).select_related('client__user'):
        d = day_summary(plan.client)
        if d['meals_logged'] == 0 and d['water_ml'] == 0:
            sent += len(notify(plan.client.user, 'Log your meals and water', 'Nothing is logged for today yet. A quick entry keeps your plan on track.', 'wellness', '/client/nutrition', f'wellness:{plan.client_id}:{today()}'))
    return sent
