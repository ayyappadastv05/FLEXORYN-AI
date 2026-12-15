import pytest

from apps.memberships.models import MembershipPlan

pytestmark = pytest.mark.django_db


def test_public_plans_are_listed_without_signing_in_and_hide_inactive(anon):
    MembershipPlan.objects.create(name='Monthly', duration_days=30, price=999, features=['Gym floor'])
    MembershipPlan.objects.create(name='Hidden', duration_days=30, price=100, is_active=False)
    r = anon.get('/api/public/plans/')
    assert r.status_code == 200
    assert [p['name'] for p in r.data] == ['Monthly']
    assert set(r.data[0]) == {'id', 'name', 'description', 'duration_days', 'price', 'features', 'is_featured'}
