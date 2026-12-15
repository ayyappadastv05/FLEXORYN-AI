# Removes records created by the browser specs (names start with "E2E"). Run: cd backend && python manage.py shell < ../e2e/cleanup_e2e.py
from django.contrib.auth import get_user_model
from apps.memberships.models import MembershipPlan, Offer
U = get_user_model()
a = U.objects.filter(email__startswith='e2e.').delete()
b = Offer.objects.filter(title__startswith='E2E').delete()
n = 0
for p in MembershipPlan.objects.filter(name__startswith='E2E'):
    try: p.delete(); n += 1
    except Exception: pass
print('cleanup', a[0], b[0], n)
