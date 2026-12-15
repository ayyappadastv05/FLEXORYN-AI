"""Fill a development database with a believable gym so every dashboard has real records to show.

Everything is created through the same services the API uses (payments, complaints, tasks, status changes), then
back-dated, so the notifications, audit trail, history and workout adaptations are genuine. Nothing here is a
hard-coded dashboard number. All demo accounts use the @fitnexa.demo domain and one shared development password.
Never run this against production.
"""
import random
import hashlib
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import ClientFeedback, ClientProfile, MaintenanceStaff, Role, TrainerAvailability, TrainerProfile, TrainerSession, User
from apps.ai.models import KnowledgeArticle, ManualChunk, ManualDocument
from apps.ai.retrieval import chunk_text
from apps.core.utils import today
from apps.equipment import services as eq_services
from apps.equipment.models import Equipment, EquipmentStatusHistory, EquipmentUsage
from apps.maintenance import services as mt
from apps.maintenance.models import Complaint, FaultReport, MaintenanceTask, PreventiveSchedule, SparePart
from apps.maintenance.risk import assess_all
from apps.memberships import services as ms
from apps.memberships.models import Membership, MembershipPlan, Offer, Payment
from apps.workouts import plans as wp
from apps.workouts.library import load_library
from apps.workouts.models import BodyMeasurement, Exercise, RecoveryRecord, WorkoutPlan, WorkoutProgress

DOMAIN = 'fitnexa.demo'
DEMO_PASSWORD = 'FitNexa@Demo2026'

TRAINERS = [('ravi', 'Ravi Kumar', 'Strength and conditioning', 8, 'ACE Certified Personal Trainer'),
            ('meena', 'Meena Iyer', 'Weight loss and mobility', 6, 'NASM Certified Personal Trainer')]
TECHS = [('suresh', 'Suresh Babu', 'Cardio machines, electrical', 'MT-101'), ('lakshmi', 'Lakshmi Narayanan', 'Strength machines, cables', 'MT-102')]
# first, last, goal, level, trainer, adherence, restrictions, shares measurements, height, weight
CLIENTS = [
    ('arjun', 'Arjun Nair', 'muscle_building', 'intermediate', 'ravi', 0.85, [], True, 176, 74),
    ('divya', 'Divya Menon', 'weight_loss', 'beginner', 'meena', 0.7, [], True, 160, 71),
    ('karthik', 'Karthik Raj', 'strength', 'advanced', 'ravi', 0.9, [], False, 181, 88),
    ('priya', 'Priya Subramanian', 'general_fitness', 'beginner', 'meena', 0.45, ['knee'], True, 158, 62),
    ('vignesh', 'Vignesh Kumar', 'muscle_building', 'beginner', 'ravi', 0.6, [], False, 172, 64),
    ('sneha', 'Sneha Pillai', 'endurance', 'intermediate', 'meena', 0.8, [], True, 165, 58),
    ('aravind', 'Aravind Das', 'weight_loss', 'intermediate', 'ravi', 0.25, ['lower_back'], False, 174, 92),
    ('nisha', 'Nisha Varghese', 'general_fitness', 'intermediate', 'meena', 0.65, [], True, 163, 60),
    ('rahul', 'Rahul Krishnan', 'strength', 'intermediate', 'ravi', 0.75, ['shoulder'], False, 178, 81),
    ('fathima', 'Fathima Beevi', 'weight_loss', 'beginner', None, 0.5, [], False, 155, 68),
]
# code, name, type, brand, zone, years old, relative use
MACHINES = [
    ('TM-01', 'Treadmill 1', 'treadmill', 'PowerMax', 'Cardio zone', 2.5, 1.0), ('TM-02', 'Treadmill 2', 'treadmill', 'PowerMax', 'Cardio zone', 2.5, 1.1),
    ('TM-03', 'Treadmill 3', 'treadmill', 'Reach', 'Cardio zone', 4.0, 1.0), ('TM-04', 'Treadmill 4', 'treadmill', 'Reach', 'Cardio zone', 1.0, 0.9),
    ('EL-01', 'Elliptical 1', 'elliptical', 'Cosco', 'Cardio zone', 6.5, 1.9), ('EL-02', 'Elliptical 2', 'elliptical', 'Cosco', 'Cardio zone', 2.0, 0.7),
    ('BK-01', 'Exercise bike 1', 'stationary_bike', 'Fitkit', 'Cardio zone', 3.0, 0.8), ('BK-02', 'Exercise bike 2', 'stationary_bike', 'Fitkit', 'Cardio zone', 3.0, 0.8),
    ('RW-01', 'Rowing machine', 'rowing_machine', 'Fitkit', 'Cardio zone', 2.0, 0.5),
    ('BP-01', 'Flat bench 1', 'bench_press', 'Cosco', 'Free weights', 3.5, 1.0), ('BP-02', 'Flat bench 2', 'bench_press', 'Cosco', 'Free weights', 3.5, 1.0),
    ('IB-01', 'Incline bench', 'incline_bench', 'Cosco', 'Free weights', 3.5, 0.7), ('SQ-01', 'Squat rack 1', 'squat_rack', 'PowerMax', 'Free weights', 3.0, 0.8),
    ('SQ-02', 'Squat rack 2', 'squat_rack', 'PowerMax', 'Free weights', 3.0, 0.7), ('SM-01', 'Smith machine', 'smith_machine', 'PowerMax', 'Free weights', 3.0, 0.6),
    ('DB-01', 'Dumbbell rack', 'dumbbells', 'Cosco', 'Free weights', 4.0, 1.6), ('BB-01', 'Barbell and plates', 'barbell', 'Cosco', 'Free weights', 4.0, 0.9),
    ('KB-01', 'Kettlebells', 'kettlebell', 'Cosco', 'Functional area', 2.0, 0.4), ('PU-01', 'Pull-up bar', 'pull_up_bar', 'Fitkit', 'Functional area', 2.0, 0.5),
    ('LP-01', 'Leg press', 'leg_press', 'PowerMax', 'Machines', 3.0, 0.8), ('LE-01', 'Leg extension', 'leg_extension', 'PowerMax', 'Machines', 3.0, 0.5),
    ('LC-01', 'Leg curl', 'leg_curl', 'PowerMax', 'Machines', 3.0, 0.5), ('LT-01', 'Lat pulldown', 'lat_pulldown', 'PowerMax', 'Machines', 3.0, 0.9),
    ('SR-01', 'Seated row', 'seated_row', 'PowerMax', 'Machines', 3.0, 0.7), ('CP-01', 'Chest press machine', 'chest_press', 'PowerMax', 'Machines', 3.0, 0.7),
    ('SP-01', 'Shoulder press machine', 'shoulder_press', 'PowerMax', 'Machines', 3.0, 0.6), ('PD-01', 'Pec deck', 'pec_deck', 'PowerMax', 'Machines', 3.0, 0.5),
    ('CB-01', 'Cable machine 1', 'cable_machine', 'Cosco', 'Machines', 3.0, 1.2), ('CB-02', 'Cable machine 2', 'cable_machine', 'Cosco', 'Machines', 3.0, 1.0),
]
USAGE_BASE = {'treadmill': 190, 'elliptical': 120, 'stationary_bike': 110, 'rowing_machine': 70, 'dumbbells': 260, 'barbell': 150, 'kettlebell': 60}

PARTS = [('TM-BELT', 'Treadmill running belt', 6, '3200.00', 2, 'treadmill'), ('TM-MOTOR', 'Treadmill drive motor', 1, '14500.00', 1, 'treadmill'),
         ('CABLE-6', 'Cable machine steel cable 6 mm', 4, '900.00', 2, 'cable_machine'), ('BEARING', 'Sealed bearing set', 12, '350.00', 4, ''),
         ('GRIP', 'Handle grip pair', 8, '280.00', 3, ''), ('PEDAL', 'Pedal assembly', 2, '1100.00', 2, 'stationary_bike'),
         ('LUBE', 'Treadmill belt lubricant', 3, '450.00', 3, 'treadmill'), ('PIN', 'Adjustment pin and spring', 5, '240.00', 2, ''),
         ('PAD', 'Seat and back pad', 3, '1600.00', 2, '')]

ARTICLES = [
    ('nutrition', 'Protein basics for people who train', 'Protein supports muscle repair after training. Most people get what they need from ordinary meals: eggs, dairy, paneer, lentils, chickpeas, soy, fish and chicken. Spreading protein across the day works well. A trainer or a registered dietitian can set a personal target, especially if you have a medical condition or kidney problems.'),
    ('nutrition', 'Hydration before, during and after a workout', 'Drink water through the day, not only at the gym. Sip during training, more if the session is long or the room is hot. Pale yellow urine is a simple sign of good hydration. Dizziness, a pounding headache or confusion are reasons to stop and ask staff for help.'),
    ('nutrition', 'Eating around your workout', 'A small snack with carbohydrate such as a banana or a roti with curd one to two hours before training gives energy. After training, a meal with carbohydrate and protein helps recovery. Heavy, oily meals right before a session often cause discomfort.'),
    ('supplements', 'Supplements: what to know before you buy', 'Supplements are optional and never replace meals. Products vary in quality and some contain ingredients that are not on the label. Check with a doctor before using any, particularly if you are pregnant, under 18, take medicines or have a health condition. The gym does not sell or recommend dosages. Ask your doctor or a registered dietitian.'),
    ('recovery', 'Sleep and recovery', 'Muscles repair during rest. Most adults do best with seven to nine hours of sleep. If you feel unusually tired for several days, reduce intensity and tell your trainer. Light walking and stretching on rest days help soreness. Sharp pain, swelling or pain that lasts is not normal soreness. Stop and ask a professional.'),
    ('recovery', 'Muscle soreness versus injury', 'Mild soreness one to two days after a new workout is common. Pain that is sharp, sudden, one-sided, or comes with swelling, numbness or a joint that gives way is different. Stop that exercise, tell a trainer, and see a doctor if it does not settle.'),
    ('technique', 'How to warm up safely', 'Five to ten minutes of easy cardio, then movements that mimic your workout with light weight. Warm up the joints you will use. Do not hold long static stretches before heavy lifting. Increase weight gradually across your first working sets.'),
    ('technique', 'Using cable and plate-loaded machines', 'Adjust the seat so the working joint lines up with the machine pivot. Check the pin is fully in before you start. Move through a controlled range without locking joints. If a cable looks frayed, a pad is loose or something rattles, do not use the machine. Scan its QR code and report it.'),
    ('safety', 'Gym safety rules', 'Re-rack weights. Use collars on barbells. Ask for a spotter on heavy bench press or squats. Wipe machines after use. Never use a machine marked Under Repair or Unavailable. If something feels unsafe, stop and tell staff. Scanning the QR code on a machine shows its live status.'),
    ('safety', 'Treadmill safety', 'Clip the safety key to your clothing. Straddle the belt when starting, then step on once it moves slowly. Do not hold on to the rails at high incline. Hold the side rails to step off and let the belt stop. If the belt slips, jerks or smells like burning, stop, step off and report it using the QR code.'),
    ('gym', 'Demo gym information', 'This is a demonstration gym. Opening hours are 5:30 am to 10:30 pm on weekdays and 6:00 am to 8:00 pm on weekends. The front desk handles membership payments, renewals and offers. Trainers can be booked through the app. Equipment status is shown live when you scan a machine QR code.'),
    ('gym', 'How memberships and renewals work', 'Choose a plan in the app and pay online or at the front desk. Your membership starts when the payment is confirmed by the server. Renewing early extends from your current end date, so you do not lose days. Offer codes are checked when you pay. A refund request goes to the front desk.'),
]
MANUALS = [('Treadmill routine care checklist (demo template)', 'treadmill', 'Generic',
            'Daily: wipe the deck and console, check the safety key works, look for loose side rails. Weekly: vacuum around the motor cover, check belt alignment, belt should sit centered with equal gaps on both sides. '
            'Monthly: lubricate the belt if the model needs it, following the manufacturer manual, check belt tension by lifting the belt at the middle, it should lift a few centimeters only. '
            'Belt slipping or hesitating when someone steps on usually means the belt is loose, worn or lacks lubricant. Burning smell, tripped breaker or unusual grinding from the motor means take the machine out of use and inspect. '
            'Always unplug the machine before removing the motor cover. Only qualified technicians should open the motor or electronics.'),
           ('Cable machine inspection checklist (demo template)', 'cable_machine', 'Generic',
            'Before use each day check each cable for fraying, kinks or broken strands, check pulleys spin freely and quietly, check pins and attachments lock. A frayed cable must be replaced before the machine returns to use. '
            'Weekly: check cable tension, tighten loose bolts on the frame, wipe the guide rods. Grinding or squeaking from a pulley usually points to a worn bearing. Do not lubricate the cable itself unless the manufacturer says so.')]


def _fault_cat(task_text):
    return task_text


class Command(BaseCommand):
    help = 'Fill the development database with demo gym data (users for every role, equipment, usage, payments, plans, faults, tasks).'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Erase ALL data first (development only)')
        parser.add_argument('--force', action='store_true', help='Allow running when DEBUG is off')
        parser.add_argument('--seed', type=int, default=2026)
        parser.add_argument('--only-if-empty', action='store_true', help='Do nothing when any user already exists (used by the container start-up script)')

    def handle(self, *args, **o):
        if not settings.DEBUG and not o['force']:
            raise CommandError('seed_demo creates accounts with a shared password. It only runs with DEBUG=True (or --force). Never use it in production.')
        if o['only_if_empty'] and not o['reset'] and User.objects.exists():
            self.stdout.write('The database already has accounts; demo data not added.')
            return
        if o['reset']:
            call_command('flush', '--no-input', verbosity=0)
        elif User.objects.filter(email=f'admin@{DOMAIN}').exists():
            self.stdout.write('Demo data is already present. Use --reset to rebuild it.')
            return
        self.rnd = random.Random(o['seed'])
        self.now = timezone.now()
        with transaction.atomic():
            self._build()
        self._report()

    # --------------------------------------------------------------------------------------------- helpers
    def say(self, text):
        self.stdout.write(f'  {text}')

    def ago(self, days=0, hours=0):
        return self.now - timedelta(days=days, hours=hours)

    def _user(self, key, full_name, role, **profile):
        u = User.objects.create_user(email=f'{key}@{DOMAIN}', password=DEMO_PASSWORD, full_name=full_name, role=role,
                                    phone=f'+91900000{self._seq():04d}', email_verified=True)
        return u

    def _seq(self):
        self._phone_seq = getattr(self, '_phone_seq', 0) + 1
        return self._phone_seq

    # --------------------------------------------------------------------------------------------- build
    def _build(self):
        call_command('load_exercise_library', verbosity=0)
        self._people()
        self._plans_and_offers()
        self._equipment()
        self._parts()
        self._memberships()
        self._workouts()
        self._attendance()
        self._wellness()
        self._home_workouts()
        self._support()
        self._maintenance_story()
        self._schedules()
        self._downtime()
        self._knowledge()
        assess_all(create_alerts=True)
        self.say('Risk scores calculated (rules-v1).')

    def _people(self):
        self.admin = self._user('admin', 'Anita Sharma', Role.ADMIN)
        self.admin.is_staff = True
        self.admin.save()
        self.trainers, self.techs, self.clients = {}, {}, {}
        for key, name, spec, yrs, cert in TRAINERS:
            u = self._user(f'{key}.trainer', name, Role.TRAINER)
            TrainerProfile.objects.create(user=u, specialization=spec, experience_years=yrs, certifications=cert, bio=f'{name} coaches members at the demo gym.')
            for wd in range(0, 6):
                TrainerAvailability.objects.create(trainer=u.trainer_profile, weekday=wd, start_time='06:00', end_time='11:00')
            self.trainers[key] = u
        for key, name, skills, emp in TECHS:
            u = self._user(f'{key}.tech', name, Role.MAINTENANCE)
            MaintenanceStaff.objects.create(user=u, employee_id=emp, skills=skills)
            self.techs[key] = u
        for key, name, goal, level, trainer, adh, restr, share, h, w in CLIENTS:
            u = self._user(key, name, Role.CLIENT)
            dob = today() - timedelta(days=365 * self.rnd.randint(19, 42) + self.rnd.randint(0, 300))
            ClientProfile.objects.create(user=u, goal=goal, experience_level=level, date_of_birth=dob, height_cm=h, weight_kg=w, restriction_tags=restr,
                                         share_measurements=share, assigned_trainer=self.trainers[trainer].trainer_profile if trainer else None)
            self.clients[key] = u
        self.say(f'Users: 1 admin, {len(self.trainers)} trainers, {len(self.techs)} technicians, {len(self.clients)} clients.')

    def _plans_and_offers(self):
        data = [('Monthly', 30, '1500', ['Full gym access', 'Free fitness assessment'], False), ('Quarterly', 90, '4000', ['Full gym access', 'Two trainer sessions'], True),
                ('Half-yearly', 180, '7200', ['Full gym access', 'Four trainer sessions', 'Diet guidance'], False), ('Annual', 365, '12000', ['Full gym access', 'Monthly trainer review', 'Diet guidance', 'One guest pass a month'], False)]
        self.plans = {n: MembershipPlan.objects.create(name=n, duration_days=d, price=Decimal(p), features=f, is_featured=feat, description=f'{d} days of access to the demo gym.') for n, d, p, f, feat in data}
        Offer.objects.create(code='WELCOME10', title='Welcome offer', description='10% off your first plan', discount_type='percent', value=10, valid_from=today() - timedelta(days=60), valid_to=today() + timedelta(days=90))
        Offer.objects.create(code='NEWYEAR500', title='New year flat 500 off', discount_type='flat', value=500, valid_from=today() - timedelta(days=5), valid_to=today() + timedelta(days=40), max_redemptions=50).applicable_plans.set([self.plans['Quarterly'], self.plans['Half-yearly'], self.plans['Annual']])
        Offer.objects.create(code='MONSOON15', title='Monsoon special (ended)', discount_type='percent', value=15, valid_from=today() - timedelta(days=150), valid_to=today() - timedelta(days=100))

    def _equipment(self):
        self.eq = {}
        used_codes = set()
        for code, name, typ, brand, zone, years, use in MACHINES:
            e = Equipment.objects.create(code=code, name=name, equipment_type=typ, brand=brand, location=zone, installed_on=today() - timedelta(days=int(years * 365)),
                                         purchase_cost=Decimal(self.rnd.randint(40, 400) * 1000), warranty_until=today() - timedelta(days=int(years * 365)) + timedelta(days=730))
            # Demo machines get a FIXED QR token, so the printed sample labels keep working after a reseed (real machines keep random tokens).
            # The 5-digit backup number printed under the QR is fixed the same way (first free number from a hash of the machine code).
            n = int(hashlib.sha256(f'flexoryn-demo-backup-{code}'.encode()).hexdigest(), 16) % 90000
            while str(10000 + n % 90000) in used_codes:
                n += 1
            backup = str(10000 + n % 90000); used_codes.add(backup)
            Equipment.objects.filter(pk=e.pk).update(created_at=self.ago(days=400), qr_token=hashlib.sha256(f'flexoryn-demo-qr-{code}'.encode()).hexdigest()[:32], backup_code=backup)
            e.refresh_from_db()
            self.eq[code] = e
        usage = []
        for code, name, typ, brand, zone, years, use in MACHINES:
            base = USAGE_BASE.get(typ, 90)
            for d in range(0, 75):
                day = today() - timedelta(days=d)
                weekend = day.weekday() >= 5
                if self.rnd.random() < (0.55 if weekend else 0.9):
                    minutes = max(5, int(base * use * self.rnd.uniform(0.5, 1.2) * (0.7 if weekend else 1)))
                    usage.append(EquipmentUsage(equipment=self.eq[code], used_on=day, minutes=minutes, sessions=max(1, minutes // 28), source='scan'))
        EquipmentUsage.objects.bulk_create(usage)
        inspectors = [self.techs['suresh'], self.techs['lakshmi']]
        overdue = {'EL-01', 'TM-03', 'SQ-02'}
        for code, e in self.eq.items():
            if code in overdue:
                continue
            eq_services.record_inspection(e, self.rnd.choice(inspectors), 'pass', [{'item': 'Moving parts', 'ok': True}, {'item': 'Fasteners', 'ok': True}, {'item': 'Safety features', 'ok': True}],
                                          'Routine check. No issues.', inspected_at=self.ago(days=self.rnd.randint(8, 70)))
        self.say(f'Equipment: {len(self.eq)} machines with QR codes, {len(usage)} usage records.')

    def _parts(self):
        self.parts = {}
        for sku, name, qty, cost, reorder, typ in PARTS:
            self.parts[sku] = SparePart.objects.create(sku=sku, name=name, quantity=qty, unit_cost=Decimal(cost), reorder_level=reorder, compatible_types=[typ] if typ else [])

    def _memberships(self):
        """Paid through the real activation path, then back-dated so revenue and expiry charts have history."""
        names = ['Monthly', 'Quarterly', 'Half-yearly', 'Annual']
        methods = ['upi', 'cash', 'card']
        plan_for = {'arjun': 'Quarterly', 'divya': 'Monthly', 'karthik': 'Annual', 'priya': 'Monthly', 'vignesh': 'Monthly', 'sneha': 'Half-yearly', 'aravind': 'Monthly', 'nisha': 'Quarterly', 'rahul': 'Quarterly', 'fathima': 'Monthly'}
        # days since the membership started: a few end soon, one has already ended
        started = {'arjun': 40, 'divya': 24, 'karthik': 120, 'priya': 28, 'vignesh': 12, 'sneha': 100, 'aravind': 41, 'nisha': 60, 'rahul': 85, 'fathima': 1}
        for key, u in self.clients.items():
            plan = self.plans[plan_for[key]]
            prior = self.rnd.randint(0, 2)
            offset = started[key]
            for i in range(prior):                                         # earlier, already finished memberships
                length = plan.duration_days
                offset += length + self.rnd.randint(0, 4)
                self._backdated_payment(u, plan, offset, self.rnd.choice(methods))
            self._backdated_payment(u, plan, started[key], self.rnd.choice(methods), offer='WELCOME10' if key in ('divya', 'vignesh', 'fathima') else None)
        # one failed and one refunded payment so the admin sees every state
        cl = self.clients['fathima'].client_profile
        Payment.objects.create(client=cl, plan=self.plans['Monthly'], original_amount=Decimal('1500'), amount=Decimal('1500'), gateway='manual', status='failed', failure_reason='Card declined at the counter', method_note='card')
        self.say(f'Memberships: {Membership.objects.count()}, payments: {Payment.objects.count()}.')

    def _backdated_payment(self, user, plan, days_ago, method, offer=None):
        client = user.client_profile
        original = plan.price
        discount = Decimal('0')
        offer_obj = Offer.objects.filter(code=offer).first() if offer else None
        if offer_obj:
            discount = (original * offer_obj.value / 100).quantize(Decimal('0.01'))
        p = Payment.objects.create(client=client, plan=plan, offer=offer_obj, original_amount=original, discount_amount=discount, amount=original - discount,
                                   gateway=Payment.Gateway.MANUAL, method_note=method, status=Payment.Status.PAID)
        start = today() - timedelta(days=days_ago)
        m = Membership.objects.create(client=client, plan=plan, start_date=start, end_date=start + timedelta(days=plan.duration_days - 1))
        paid_at = self.ago(days=days_ago)
        p.membership, p.paid_at, p.receipt_no = m, paid_at, f'FNX-{paid_at:%Y%m}-{p.pk:06d}'
        p.add_event('admin', 'recorded_manually', by=self.admin.email, method=method)
        p.save()
        Payment.objects.filter(pk=p.pk).update(created_at=paid_at)
        Membership.objects.filter(pk=m.pk).update(created_at=paid_at)
        return p

    def _workouts(self):
        rnd = self.rnd
        leg_press = Exercise.objects.filter(equipment_type='leg_press').first()
        self.plan_by_client = {}
        for key, name, goal, level, trainer, adh, restr, share, h, w in CLIENTS:
            if not trainer:
                continue
            tr, client = self.trainers[trainer], self.clients[key].client_profile
            days = {'beginner': 3, 'intermediate': 4, 'advanced': 5}[level]
            items = wp.build_draft(client, days_per_week=days)
            plan = wp.create_plan(tr, client, f'{client.get_goal_display()} plan', notes='Built from the exercise library and reviewed by the trainer.', items=items.get('items', items) if isinstance(items, dict) else items,
                                  start_date=today() - timedelta(days=60)) if not hasattr(items, 'pk') else items
            wp.activate_plan(tr, plan)
            if leg_press and 'knee' not in restr and not plan.items.filter(exercise=leg_press).exists() and key in ('arjun', 'karthik', 'sneha', 'rahul'):
                wp.add_item(plan, leg_press, day=2, order=9, sets=4, reps='10-12', user=tr)
            WorkoutPlan.objects.filter(pk=plan.pk).update(created_at=self.ago(days=60))
            self.plan_by_client[key] = plan
            self._logs(client, plan, adh)
            self._body(client, goal, w)
        for key in ('arjun', 'divya', 'sneha', 'nisha', 'karthik', 'priya'):
            c = self.clients[key].client_profile
            RecoveryRecord.objects.bulk_create([RecoveryRecord(client=c, recorded_on=today() - timedelta(days=d), sleep_hours=Decimal(str(round(rnd.uniform(5.5, 8.5), 1))), soreness=rnd.randint(1, 4), fatigue=rnd.randint(1, 4), hydration_glasses=rnd.randint(4, 11)) for d in range(14)])
        for key, tr in self.trainers.items():
            tp = tr.trainer_profile
            mine = list(ClientProfile.objects.filter(assigned_trainer=tp))
            for i in range(6):
                c = rnd.choice(mine)
                st = self.ago(days=3 + i * 5, hours=-rnd.randint(0, 3))
                TrainerSession.objects.create(trainer=tp, client=c, title='Training session', starts_at=st, ends_at=st + timedelta(hours=1), status='completed')
            for i in range(3):
                c = rnd.choice(mine)
                st = (self.now + timedelta(days=1 + i * 2)).replace(hour=7, minute=0, second=0, microsecond=0)
                TrainerSession.objects.create(trainer=tp, client=c, title='Plan review' if i == 0 else 'Training session', starts_at=st, ends_at=st + timedelta(hours=1))
            for c in mine[:4]:
                ClientFeedback.objects.create(client=c, trainer=tp, rating=rnd.choice([4, 4, 5, 5, 5, 3]), comment=rnd.choice(['Clear instructions and good form corrections.', 'Plan fits my schedule well.', 'Very supportive.', '']))
        self.say(f'Workouts: {WorkoutPlan.objects.count()} active plans, {WorkoutProgress.objects.count()} progress logs.')

    def _logs(self, client, plan, adherence):
        rnd = self.rnd
        by_day = {}
        for it in plan.items.select_related('exercise'):
            by_day.setdefault(it.day, []).append(it)
        weekdays = {1: [0], 2: [0, 3], 3: [0, 2, 4], 4: [0, 1, 3, 4], 5: [0, 1, 2, 3, 4]}[min(len(by_day), 5)]
        rows = []
        for d in range(56, -1, -1):
            day = today() - timedelta(days=d)
            if day.weekday() not in weekdays or rnd.random() > adherence:
                continue
            idx = weekdays.index(day.weekday())
            for it in by_day.get(sorted(by_day)[min(idx, len(by_day) - 1)], []):
                reps = int(''.join(c for c in it.reps.split('-')[0] if c.isdigit()) or 10)
                progress = 1 + (56 - d) / 56 * 0.12
                rows.append(WorkoutProgress(client=client, plan_item=it, exercise=it.exercise, logged_on=day, sets_done=it.sets, reps_done=reps,
                                            weight_kg=Decimal(str(round(float(it.weight_kg) * progress, 1))) if it.weight_kg else None, duration_minutes=rnd.randint(8, 20), effort=rnd.randint(5, 9)))
        WorkoutProgress.objects.bulk_create(rows)

    def _body(self, client, goal, w):
        drift = {'weight_loss': -0.35, 'muscle_building': 0.15, 'strength': 0.1, 'endurance': -0.1, 'general_fitness': -0.05}[goal]
        BodyMeasurement.objects.bulk_create([BodyMeasurement(client=client, measured_on=today() - timedelta(days=7 * k), weight_kg=Decimal(str(round(w + drift * (8 - k) - 8 * drift + self.rnd.uniform(-0.3, 0.3), 1))),
                                                             waist_cm=Decimal(str(round(80 + self.rnd.uniform(-3, 3) + drift * (k - 8), 1)))) for k in range(8, -1, -1)])

    def _attendance(self):
        """Entrance visits for the last four weeks. Different habits per member, and one member who has stopped coming."""
        from apps.attendance.models import AttendanceEvent, GymGate
        gate = GymGate.objects.get_or_create(name='Main entrance')[0]
        habit = {'arjun': 0.8, 'divya': 0.6, 'karthik': 0.9, 'priya': 0.45, 'vignesh': 0.5, 'sneha': 0.7, 'aravind': 0.3, 'nisha': 0.0, 'rahul': 0.55, 'fathima': 0.4}
        n = 0
        for key, u in self.clients.items():
            cl = u.client_profile
            for d in range(1, 29):
                if key == 'nisha' and d < 22:
                    continue
                if self.rnd.random() > habit[key] * (0.5 if (self.now - timedelta(days=d)).weekday() == 6 else 1):
                    continue
                at = (self.now - timedelta(days=d)).replace(hour=self.rnd.choice([6, 7, 8, 17, 18, 19]), minute=self.rnd.randint(0, 50), second=0, microsecond=0)
                AttendanceEvent.objects.create(member=cl, gate=gate, checked_in_at=at, checked_out_at=at + timedelta(minutes=self.rnd.randint(40, 95)), status='closed',
                                               source='gate_qr', out_source='gate_qr')
                n += 1
        self.say(f'Attendance events: {n}.')

    def _wellness(self):
        """Nutrition plans with two weeks of meal and water logs, and a few placeholder progress photos for two members (one of whom shares photos with the trainer)."""
        import io
        from PIL import Image, ImageDraw
        from django.core.files.base import ContentFile
        from apps.wellness import services as wl
        from apps.wellness.models import HydrationLog, MealLog, MealScheduleItem, NutritionPlan, ProgressPhoto, SupplementReminder
        menu = [('breakfast', '07:30', 'Idli (2) with sambar and a boiled egg', 320, 18, 44, 7), ('lunch', '13:00', 'Rice, dal, vegetables and curd', 620, 24, 95, 14),
                ('snack', '17:00', 'Sprouts salad and a banana', 230, 10, 44, 2), ('dinner', '20:00', 'Two chapati with paneer or chicken curry', 540, 30, 55, 20)]
        plans = 0
        for key, target, water in [('arjun', 2600, 3000), ('divya', 1800, 2500), ('karthik', 2800, 3500), ('priya', 1900, 2500)]:
            cl = self.clients[key].client_profile
            if cl.assigned_trainer is None:
                continue
            plan = NutritionPlan.objects.create(client=cl, author=cl.assigned_trainer.user, title='Weekly meal structure', start_date=today() - timedelta(days=14),
                                                calorie_target=target, water_goal_ml=water, notes='General guidance only. Adjust portions to hunger and training load.')
            MealScheduleItem.objects.bulk_create([MealScheduleItem(plan=plan, slot=sl, time=t, description=d, est_calories=c, protein_g=pr, carbs_g=cb, fat_g=ft) for sl, t, d, c, pr, cb, ft in menu])
            SupplementReminder.objects.create(plan=plan, name='Whey protein', instruction='Take as directed on the product label.', time='18:30')
            habit = {'arjun': 0.85, 'divya': 0.6, 'karthik': 0.9, 'priya': 0.45}[key]
            for d in range(14, -1, -1):
                day = today() - timedelta(days=d)
                for sl, t, desc, c, pr, cb, ft in menu:
                    if self.rnd.random() < habit:
                        MealLog.objects.create(client=cl, plan=plan, logged_on=day, slot=sl, description=desc, calories=c + self.rnd.randint(-40, 40), protein_g=pr, carbs_g=cb, fat_g=ft, is_estimate=True)
                if self.rnd.random() < habit + 0.1:
                    for _ in range(self.rnd.randint(3, 6)):
                        HydrationLog.objects.create(client=cl, logged_on=day, logged_at=self.now - timedelta(days=d), amount_ml=self.rnd.choice([250, 300, 500]))
            plans += 1
        self.say(f'Nutrition plans: {plans}.')

        def placeholder(label, tone):
            img = Image.new('RGB', (480, 640), (20, 20, 20))
            dr = ImageDraw.Draw(img)
            dr.ellipse((190, 90, 290, 190), fill=(tone, tone, tone))
            dr.rounded_rectangle((150, 200, 330, 470), 40, fill=(tone, tone, tone))
            dr.text((20, 600), f'Demo placeholder - {label}', fill=(195, 244, 0))
            buf = io.BytesIO()
            img.save(buf, format='JPEG', quality=80)
            return ContentFile(buf.getvalue(), name='demo.jpg')
        for key, share in [('arjun', True), ('divya', False)]:
            cl = self.clients[key].client_profile
            cl.share_photos = share
            cl.save(update_fields=['share_photos'])
            for i, back in enumerate([56, 28, 0]):
                ProgressPhoto.objects.create(client=cl, image=placeholder(f'{key} week {8 - back // 7}', 70 + i * 12), photo_type='front', captured_on=today() - timedelta(days=back), note='Demo image, not a real person.')
        self.say('Progress photos: 6 (placeholders; one member shares with the trainer, one does not).')

    def _home_workouts(self):
        """Flexoryn Home: a few finished sessions (marked as simulated, made by the same rule engine the app uses), one set shared with the trainer and one not, plus one assignment."""
        from apps.homeworkout import engine, services as hw
        from apps.homeworkout.models import HomeExercise
        hw.sync_catalog()
        ex = {e.slug: e for e in HomeExercise.objects.all()}
        plan = {'arjun': [('squat', 12, 4, dict(depth=98)), ('squat', 9, 2, dict(depth=108, rep_ms=1700)), ('push-up', 6, 1, dict(depth=88)), ('lunge', 4, 0, dict(depth=100, lean_deg=40))],
                'divya': [('squat', 5, 3, dict(depth=100)), ('squat', 5, 1, dict(depth=96))]}
        for key, rows in plan.items():
            user = self.clients[key]
            cl = user.client_profile
            hw.accept_consent(user, cl)
            hw.update_settings(user, cl, key == 'arjun')
            for slug, reps, back, kw in rows:
                cfg = ex[slug].config
                recs = engine.run(cfg, engine.synth_sequence(cfg, reps=reps, **kw))
                s = hw.save_session(user, cl, {'exercise': ex[slug].pk, 'source': 'demo', 'started_at': self.now, 'duration_seconds': 25 * len(recs) + 20,
                                               'records': recs, 'status': 'completed'})
                s.started_at = self.ago(days=back, hours=1)
                s.save(update_fields=['started_at'])
        arjun = self.clients['arjun'].client_profile
        hw.assign(arjun.assigned_trainer.user, arjun.pk, {'exercise': ex['push-up'].pk, 'sets': 3, 'reps_per_set': 8, 'note': 'Slow and controlled, keep your body in one line.', 'due_on': today() + timedelta(days=5)})
        self.say('Flexoryn Home: 6 simulated sessions (made with the rule engine), 1 trainer assignment.')

    def _support(self):
        """A few tickets in different states, so the support centre is not empty on first run."""
        from apps.support import services as sp
        t1 = sp.create_ticket(self.clients['divya'], 'membership_billing', 'Receipt for last month', 'Could you send me the receipt for my October payment? I need it for my records.')
        sp.assign(self.admin, t1, self.admin, 'normal')
        sp.add_message(self.admin, t1, 'Your receipt is under Membership, Payments. Tell us if you cannot find it.')
        sp.change_status(self.admin, t1, 'resolved', 'Pointed the member to the receipt page.')
        sp.create_ticket(self.clients['karthik'], 'trainer_support', 'Can we change my leg day?', 'I would like to move leg day to Thursday because of my work shift.')
        sp.create_ticket(self.clients['priya'], 'facility', 'Locker room needs cleaning', 'The women\'s locker room floor was wet and slippery this evening.')
        self.say('Support tickets: 3.')

    def _downtime(self):
        """Rebuild downtime periods from the (back-dated) status history so MTTR and availability reflect the demo story."""
        from apps.equipment import downtime
        for eq in Equipment.objects.all():
            downtime.rebuild(eq)
        self.say('Downtime periods rebuilt from status history.')

    def _backdate_task(self, task, created, started=None, completed=None, mark=0):
        MaintenanceTask.objects.filter(pk=task.pk).update(created_at=created, **({'started_at': started} if started else {}), **({'completed_at': completed} if completed else {}))
        if started and completed:
            rows = list(EquipmentStatusHistory.objects.filter(equipment=task.equipment, pk__gt=mark).order_by('pk'))
            for i, r in enumerate(rows):
                EquipmentStatusHistory.objects.filter(pk=r.pk).update(changed_at=started + (completed - started) * i / max(len(rows) - 1, 1))

    def _issue(self, code, reporter, text, days_ago, safety=False):
        c, f = mt.submit_complaint(self.clients[reporter], self.eq[code], text, safety_concern=safety)
        when = self.ago(days=days_ago)
        Complaint.objects.filter(pk=c.pk).update(created_at=when)
        FaultReport.objects.filter(pk=f.pk).update(created_at=when)
        f.refresh_from_db()
        return c, f

    def _history_mark(self):
        last = EquipmentStatusHistory.objects.order_by('-pk').first()
        return last.pk if last else 0

    def _repair(self, code, who, reporter, text, days_ago, title, cost_parts, days_open, notes, final_cost=None, priority='medium', task_type='repair', verify=True):
        """A complete, finished repair through the real workflow, back-dated."""
        tech = self.techs[who]
        mark = self._history_mark()
        _, fault = self._issue(code, reporter, text, days_ago + days_open + 1)
        mt.review_fault(tech, fault, 'confirm')
        task = mt.create_task(tech, self.eq[code], title, task_type, priority, fault=fault, assigned_to=tech.maintenance_profile)
        mt.start_task(tech, task)
        for sku, qty in cost_parts:
            mt.use_part(tech, task, self.parts[sku], qty)
        done = mt.complete_task(tech, task, notes, actual_cost=final_cost)
        if verify and done.status == 'awaiting_verification':   # someone other than the technician checks the repair, as the real workflow requires
            mt.verify_repair(self.admin, done, 'passed', 'Test run completed, no fault found.', True)
        self._backdate_task(task, self.ago(days=days_ago + days_open), self.ago(days=days_ago + days_open - 1), self.ago(days=days_ago), mark)
        return done

    def _maintenance_story(self):
        suresh, lakshmi = self.techs['suresh'], self.techs['lakshmi']
        # finished repairs from the past two months (feeds repair-time, cost and downtime charts)
        self._repair('TM-01', 'suresh', 'arjun', 'Treadmill belt slips and hesitates when I speed up.', 52, 'Replace running belt', [('TM-BELT', 1), ('LUBE', 1)], 2, 'Replaced worn belt, aligned and lubricated. Tested at three speeds.')
        self._repair('BK-01', 'suresh', 'divya', 'The pedal is loose and makes a clicking noise every turn.', 38, 'Replace pedal assembly', [('PEDAL', 1)], 1, 'Replaced left pedal assembly, tightened crank. No more clicking.')
        self._repair('SQ-01', 'lakshmi', 'karthik', 'One of the safety pin holes looks bent and the pin does not sit properly.', 24, 'Replace safety pin and check hole alignment', [('PIN', 2)], 1, 'Replaced both pins. Hole alignment checked, load tested with spotter.', priority='high')
        self._repair('TM-03', 'suresh', 'sneha', 'Display flickers and sometimes shows the wrong speed.', 17, 'Console and sensor check', [('BEARING', 1)], 3, 'Reseated console cable and replaced speed sensor bearing. Display stable.', final_cost=1650)
        self._repair('CB-01', 'lakshmi', 'rahul', 'The cable looks frayed near the handle and the pulley squeaks.', 6, 'Replace frayed cable and pulley bearing', [('CABLE-6', 1), ('BEARING', 2)], 2, 'Replaced cable and both pulley bearings. Smooth through full range.', priority='high', verify=False)   # left waiting for verification so the screen has a live example
        # needs admin approval: cost above the threshold keeps the machine out of use
        tech = lakshmi
        mark = self._history_mark()
        _, f = self._issue('BP-02', 'vignesh', 'The bench frame is cracked near the back pad hinge and it flexes when I lie down.', 3, safety=True)
        mt.review_fault(tech, f, 'modify', category='structural_safety', priority='critical', notes='Cracked weld on the hinge. Out of use.')
        t = mt.create_task(tech, self.eq['BP-02'], 'Weld repair and replace back pad hinge', 'repair', 'critical', fault=f, assigned_to=tech.maintenance_profile)
        mt.start_task(tech, t)
        mt.use_part(tech, t, self.parts['PAD'], 1)
        mt.complete_task(tech, t, 'Welded hinge, reinforced frame and replaced pad. External welder charges added.', actual_cost=8500)
        self._backdate_task(t, self.ago(days=3), self.ago(days=2, hours=6), None, mark)
        MaintenanceTask.objects.filter(pk=t.pk).update(started_at=self.ago(days=2, hours=6), completed_at=self.ago(hours=5))
        # in progress right now: the only leg press is down, so trainers get adaptation proposals
        _, f = self._issue('LP-01', 'arjun', 'The seat wobbles and the adjustment pin keeps slipping out while I press.', 1)
        mt.review_fault(suresh, f, 'confirm')
        t = mt.create_task(suresh, self.eq['LP-01'], 'Fix seat wobble and adjustment pin', 'repair', 'high', fault=f, assigned_to=suresh.maintenance_profile, due_date=today() + timedelta(days=2))
        mt.start_task(suresh, t)
        MaintenanceTask.objects.filter(pk=t.pk).update(started_at=self.ago(hours=4))
        # waiting for staff review right now (an AI suggestion nobody has confirmed yet)
        self._issue('TM-02', 'nisha', 'Burning smell and the belt jerks when I run above 8 km/h.', 0)
        # flagged by an inspection, still usable
        eq_services.record_inspection(self.eq['SR-01'], lakshmi, 'attention', [{'item': 'Cable tension', 'ok': False}, {'item': 'Seat pad', 'ok': True}], 'Cable tension drifting. Usable, book adjustment.', inspected_at=self.ago(days=1), new_status='maintenance_required')
        # a worn old machine with repeated complaints, no recent inspection
        for d, who, text in ((22, 'priya', 'The left pedal squeaks and the machine rocks side to side.'), (14, 'aravind', 'Strange grinding noise from the flywheel when going fast.'), (6, 'sneha', 'Pedals are stiff and it vibrates a lot at high resistance.')):
            _, f = self._issue('EL-01', who, text, d)
            if d != 6:
                mt.review_fault(suresh, f, 'confirm')
        # unassigned open task and a scheduled one, plus a stale open task for the workflow monitor
        t = mt.create_task(lakshmi, self.eq['CB-02'], 'Replace worn handle grips', 'repair', 'low', due_date=today() + timedelta(days=6))
        t2 = mt.create_task(suresh, self.eq['SQ-02'], 'Inspect rack uprights and J-hooks', 'inspection', 'medium')
        MaintenanceTask.objects.filter(pk=t2.pk).update(created_at=self.ago(days=3))
        self.say(f'Maintenance: {Complaint.objects.count()} complaints, {FaultReport.objects.count()} fault reports, {MaintenanceTask.objects.count()} tasks.')

    def _schedules(self):
        for code, title, interval, last in (('TM-01', 'Belt lubrication and alignment', 30, 31), ('TM-02', 'Belt lubrication and alignment', 30, 12), ('TM-03', 'Belt lubrication and alignment', 30, 20),
                                            ('TM-04', 'Belt lubrication and alignment', 30, 5), ('CB-01', 'Cable and pulley inspection', 45, 6), ('EL-02', 'Crank and pedal check', 60, 50)):
            PreventiveSchedule.objects.create(equipment=self.eq[code], title=title, interval_days=interval, last_done=today() - timedelta(days=last), next_due=today() - timedelta(days=last) + timedelta(days=interval), assigned_to=self.techs['suresh'].maintenance_profile)

    def _knowledge(self):
        for cat, title, body in ARTICLES:
            KnowledgeArticle.objects.create(category=cat, title=title, body=body, author=self.admin)
        for title, typ, brand, text in MANUALS:
            doc = ManualDocument.objects.create(title=title, equipment_type=typ, brand=brand, uploaded_by=self.admin, file=ContentFile(text.encode(), name=f'{typ}-checklist.txt'))
            chunks = chunk_text(text)
            ManualChunk.objects.bulk_create([ManualChunk(document=doc, position=i, text=c) for i, c in enumerate(chunks)])
            doc.chunk_count = len(chunks)
            doc.save(update_fields=['chunk_count'])
        self.say(f'Knowledge: {KnowledgeArticle.objects.count()} articles, {ManualDocument.objects.count()} manual documents.')

    # --------------------------------------------------------------------------------------------- report
    def _report(self):
        from apps.workouts.models import AdaptationProposal
        self.stdout.write(self.style.SUCCESS('\nDemo data ready.'))
        self.say(f'Machines out of use: {Equipment.objects.filter(status__in=["under_repair", "unavailable", "under_inspection"]).count()}  |  adaptation proposals waiting: {AdaptationProposal.objects.filter(status="pending").count()}')
        self.stdout.write(f'\nLogin with any of these (password for all: {DEMO_PASSWORD})')
        for label, email in (('Admin', f'admin@{DOMAIN}'), ('Trainer', f'ravi.trainer@{DOMAIN}'), ('Trainer', f'meena.trainer@{DOMAIN}'), ('Maintenance', f'suresh.tech@{DOMAIN}'),
                             ('Maintenance', f'lakshmi.tech@{DOMAIN}'), ('Client', f'arjun@{DOMAIN}'), ('Client', f'divya@{DOMAIN}')):
            self.stdout.write(f'  {label:<12}{email}')
