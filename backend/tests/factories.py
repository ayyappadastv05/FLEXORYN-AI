from datetime import timedelta
from decimal import Decimal

from apps.core.utils import today
from apps.memberships.models import Membership, MembershipPlan, Offer


def make_plan(name='Monthly', days=30, price='1500.00', **kw):
    return MembershipPlan.objects.create(name=name, duration_days=days, price=Decimal(price), **kw)


def make_offer(code='DIWALI20', value=20, kind='percent', days_before=1, days_after=10, **kw):
    return Offer.objects.create(code=code, title=kw.pop('title', code), discount_type=kind, value=value,
                                valid_from=today() - timedelta(days=days_before), valid_to=today() + timedelta(days=days_after), **kw)


def give_membership(client_user, plan=None, days=30, start_offset=0):
    plan = plan or make_plan(name=f'Plan{MembershipPlan.objects.count()}')
    start = today() + timedelta(days=start_offset)
    return Membership.objects.create(client=client_user.client_profile, plan=plan, start_date=start, end_date=start + timedelta(days=days - 1))


def make_equipment(code='TM-01', name='Treadmill 1', etype='treadmill', **kw):
    from apps.equipment.models import Equipment
    return Equipment.objects.create(code=code, name=name, equipment_type=etype, **kw)


def make_part(sku='BELT-1', name='Treadmill belt', qty=5, cost='1200.00', **kw):
    from apps.maintenance.models import SparePart
    return SparePart.objects.create(sku=sku, name=name, quantity=qty, unit_cost=Decimal(cost), **kw)
