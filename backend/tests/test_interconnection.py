"""Does every message between roles actually arrive, and only at the right people? One test per path, using the real API."""
import pytest

from apps.notifications.models import Notification

from .test_acceptance import DESC, make_equipment, png as complaint_png
from .test_wellness import private_dir, upload  # noqa: F401  (private_dir is an autouse fixture)
from .test_workouts import next_slot

pytestmark = pytest.mark.django_db


def got(user, **kw):
    return Notification.objects.filter(user=user, **kw).exists()


def test_member_to_trainer_ticket_and_reply_both_directions(as_client, as_trainer, trainer_user, client_user, trainer2_user, admin_user):
    r = as_client.post('/api/support/tickets/', {'category': 'trainer_support', 'subject': 'Plan feels too easy', 'description': 'I finish every set with plenty left. Can we raise the weights?'}, format='json')
    tid = r.data['id']
    assert got(trainer_user, category='support', title__contains='Support ticket')
    assert not got(trainer2_user, category='support')                       # another trainer is not told
    assert as_trainer.get(f'/api/support/tickets/{tid}/').status_code == 200
    assert as_trainer.post(f'/api/support/tickets/{tid}/reply/', {'body': 'Yes, let us add 2.5 kg next week.'}, format='json').status_code in (200, 201)
    assert got(client_user, title__contains='Reply on')                     # trainer -> member
    as_client.post(f'/api/support/tickets/{tid}/reply/', {'body': 'Great, thank you.'}, format='json')
    assert got(trainer_user, title__contains='Member replied')              # member -> trainer


def test_member_booking_reaches_trainer_and_trainer_decision_returns(as_client, as_trainer, trainer_user, client_user):
    r = as_client.post('/api/sessions/', {**next_slot(), 'title': 'Form check'}, format='json')
    assert r.status_code == 201 and got(trainer_user, title='New session booked')
    sid = r.data['id']
    assert as_trainer.post(f'/api/sessions/{sid}/cancel/', {'reason': 'Out of town'}, format='json').status_code == 200
    assert got(client_user, title__startswith='Session')


def test_member_complaint_reaches_maintenance_and_admin_and_updates_come_back(as_client, as_maint, maint_user, admin_user, client_user, trainer_user):
    tm = make_equipment()
    assert as_client.post('/api/complaints/', {'qr_token': tm.qr_token, 'description': DESC, 'photo': complaint_png()}, format='multipart').status_code == 201
    assert got(maint_user, category='complaint') and got(admin_user, category='complaint')
    assert got(client_user, category='complaint', title__contains='received')
    from apps.maintenance.models import FaultReport
    f = FaultReport.objects.get()
    assert as_maint.post(f'/api/faults/{f.pk}/review/', {'decision': 'reject', 'notes': 'Checked the belt, it runs fine.'}, format='json').status_code == 200
    assert got(client_user, title='Update on your complaint')               # maintenance -> member
    assert as_maint.get(f'/api/faults/{f.pk}/').status_code == 200


def test_progress_photo_reaches_trainer_only_with_consent(as_client, as_trainer, as_admin, trainer_user, trainer2_user, admin_user, client_user):
    cid = client_user.client_profile.pk
    # private by default: nothing is sent and the trainer cannot open it
    r = upload(as_client)
    assert r.status_code == 201 and not got(trainer_user, title__contains='progress photo')
    assert as_trainer.get(f'/api/progress-photos/?client={cid}').status_code == 403
    # turning sharing on tells the trainer, and they can now see the earlier photo
    assert as_client.patch('/api/me/', {'profile': {'share_photos': True}}, format='json').status_code == 200
    assert got(trainer_user, title__contains='shared their progress photos')
    assert as_trainer.get(f'/api/progress-photos/?client={cid}').status_code == 200
    # a new photo now notifies the trainer, who can fetch the image through the authenticated route
    pid = upload(as_client).data['id']
    n = Notification.objects.filter(user=trainer_user, title__contains='New progress photo').first()
    assert n and n.link == f'/trainer/clients/{cid}'
    assert as_trainer.get(f'/api/progress-photos/{pid}/image/').status_code == 200
    assert len(as_trainer.get(f'/api/progress-photos/timeline/?client={cid}').data['months'][0]['photos']) == 2
    # nobody else gets in or hears about it
    assert not got(trainer2_user, title__contains='progress photo') and not got(admin_user, title__contains='progress photo')
    assert as_admin.get(f'/api/progress-photos/?client={cid}').status_code == 403
    assert as_admin.get(f'/api/progress-photos/{pid}/image/').status_code in (403, 404)
    # switching it off closes access straight away
    as_client.patch('/api/me/', {'profile': {'share_photos': False}}, format='json')
    assert as_trainer.get(f'/api/progress-photos/{pid}/image/').status_code == 404
    count = Notification.objects.filter(user=trainer_user, title__contains='progress photo').count()
    upload(as_client)
    assert Notification.objects.filter(user=trainer_user, title__contains='progress photo').count() == count   # private again: silent


def test_admin_broadcast_reaches_every_role(as_admin, client_user, trainer_user, maint_user, admin_user):
    r = as_admin.post('/api/admin/notifications/broadcast/', {'title': 'Gym closed Sunday', 'message': 'Closed for a deep clean on Sunday.', 'audience': 'all'}, format='json')
    assert r.status_code == 201
    for u in (client_user, trainer_user, maint_user):
        assert got(u, title='Gym closed Sunday'), u.role
