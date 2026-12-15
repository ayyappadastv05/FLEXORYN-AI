from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.notifications.models import Notification
from apps.support import services
from apps.support.models import SupportTicket

from .conftest import client_for

pytestmark = pytest.mark.django_db
URL = '/api/support/tickets/'


def new(c, **kw):
    d = {'category': 'membership_billing', 'subject': 'Charged twice this month', 'description': 'I see two payments on my statement for November.'}
    d.update(kw)
    return c.post(URL, d, format='json')


def test_member_raises_ticket_gets_number_due_date_and_admins_are_told(as_client, admin_user, client_user):
    r = new(as_client)
    assert r.status_code == 201 and r.data['ticket_number'].startswith('SUP-') and r.data['status'] == 'open' and r.data['due_at']
    assert r.data['events'][0]['kind'] == 'created'
    assert Notification.objects.filter(user=admin_user, category='support').exists()
    assert Notification.objects.filter(user=client_user, title__contains=r.data['ticket_number']).exists()


def test_trainer_support_routes_to_the_assigned_trainer(as_client, trainer_user, as_trainer):
    r = new(as_client, category='trainer_support', subject='My plan feels too easy')
    assert r.data['status'] == 'assigned' and r.data['owner_name'] == 'Tara Trainer'
    assert as_trainer.get(URL).data['count'] == 1 if 'count' in as_trainer.get(URL).data else len(as_trainer.get(URL).data) == 1


def test_validation_rejects_bad_category_short_text_and_equipment_category(as_client):
    assert new(as_client, category='equipment_fault').status_code == 400
    assert new(as_client, subject='hi').status_code == 400
    assert new(as_client, description='short').status_code == 400


def test_duplicate_open_subject_and_open_ticket_cap(as_client):
    assert new(as_client).status_code == 201
    assert new(as_client).status_code == 409
    for i in range(4):
        assert new(as_client, subject=f'Another question number {i}').status_code == 201
    assert new(as_client, subject='One more question please').status_code == 409


def test_staff_cannot_raise_tickets(as_admin, as_trainer):
    assert new(as_admin).status_code == 403 and new(as_trainer).status_code == 403


def test_members_see_only_their_own_tickets(as_client, other_client_user):
    tid = new(as_client).data['id']
    other = client_for(other_client_user)
    assert other.get(f'{URL}{tid}/').status_code == 404
    assert other.post(f'{URL}{tid}/reply/', {'body': 'hi'}, format='json').status_code == 404
    assert (other.get(URL).data.get('results') if isinstance(other.get(URL).data, dict) else other.get(URL).data) == []


def test_other_trainer_and_unowned_tickets_are_hidden_from_trainers(as_client, trainer2_user):
    tid = new(as_client).data['id']
    assert client_for(trainer2_user).get(f'{URL}{tid}/').status_code == 404


def test_full_lifecycle_with_timeline_feedback_and_notifications(as_client, as_admin, admin_user, client_user):
    tid = new(as_client).data['id']
    assert as_admin.post(f'{URL}{tid}/assign/', {'owner': admin_user.pk, 'priority': 'high'}, format='json').data['status'] == 'assigned'
    assert as_admin.post(f'{URL}{tid}/status/', {'to': 'in_progress'}, format='json').status_code == 200
    r = as_admin.post(f'{URL}{tid}/status/', {'to': 'waiting_member', 'note': 'Can you send the statement?'}, format='json')
    assert r.data['status'] == 'waiting_member'
    r = as_client.post(f'{URL}{tid}/reply/', {'body': 'Sent by email.'}, format='json')
    assert r.data['status'] == 'in_progress'                       # the member's reply puts it back with the handler
    assert as_admin.post(f'{URL}{tid}/status/', {'to': 'resolved'}, format='json').status_code == 400   # needs a note
    r = as_admin.post(f'{URL}{tid}/status/', {'to': 'resolved', 'note': 'Refunded the duplicate payment.'}, format='json')
    assert r.data['status'] == 'resolved' and r.data['resolution_note'] and r.data['resolved_at']
    assert Notification.objects.filter(user=client_user, title__contains='resolved').exists()
    assert as_client.post(f'{URL}{tid}/feedback/', {'rating': 5, 'comment': 'Quick'}, format='json').data['feedback_rating'] == 5
    assert as_client.post(f'{URL}{tid}/feedback/', {'rating': 1}, format='json').status_code == 409
    assert as_client.post(f'{URL}{tid}/close/').data['status'] == 'closed'
    kinds = [(e['from_status'], e['to_status']) for e in as_client.get(f'{URL}{tid}/').data['events'] if e['kind'] == 'status']
    assert kinds[0] == ('open', 'assigned') and kinds[-1] == ('resolved', 'closed')
    assert as_client.post(f'{URL}{tid}/reply/', {'body': 'More'}, format='json').status_code == 409   # closed


def test_invalid_transitions_and_permissions(as_client, as_admin, as_trainer):
    tid = new(as_client).data['id']
    assert as_admin.post(f'{URL}{tid}/status/', {'to': 'closed'}, format='json').status_code == 409
    assert as_admin.post(f'{URL}{tid}/status/', {'to': 'waiting_member'}, format='json').status_code == 409
    assert as_client.post(f'{URL}{tid}/status/', {'to': 'resolved', 'note': 'x'}, format='json').status_code == 403
    assert as_trainer.post(f'{URL}{tid}/status/', {'to': 'in_progress'}, format='json').status_code == 404   # not theirs
    assert as_client.post(f'{URL}{tid}/assign/', {'priority': 'urgent'}, format='json').status_code == 403
    assert as_client.post(f'{URL}{tid}/close/').status_code == 409
    assert as_client.post(f'{URL}{tid}/feedback/', {'rating': 5}, format='json').status_code == 409          # not resolved yet


def test_internal_notes_are_invisible_to_the_member(as_client, as_admin):
    tid = new(as_client).data['id']
    assert as_client.post(f'{URL}{tid}/reply/', {'body': 'secret', 'is_internal': True}, format='json').status_code == 403
    as_admin.post(f'{URL}{tid}/reply/', {'body': 'Check the payment gateway log', 'is_internal': True}, format='json')
    as_admin.post(f'{URL}{tid}/reply/', {'body': 'Looking into it.'}, format='json')
    assert [m['body'] for m in as_client.get(f'{URL}{tid}/').data['messages']] == ['Looking into it.']
    assert len(as_admin.get(f'{URL}{tid}/').data['messages']) == 2


def test_assign_rules_and_priority_resets_due_date(as_client, as_admin, trainer_user, admin_user):
    tid = new(as_client).data['id']
    assert as_admin.post(f'{URL}{tid}/assign/', {'owner': trainer_user.pk}, format='json').status_code == 400    # billing is not a trainer ticket
    before = SupportTicket.objects.get(pk=tid).due_at
    as_admin.post(f'{URL}{tid}/assign/', {'owner': admin_user.pk, 'priority': 'urgent'}, format='json')
    assert SupportTicket.objects.get(pk=tid).due_at < before
    assert as_admin.post(f'{URL}{tid}/assign/', {'owner': 99999}, format='json').status_code == 404


def test_reopen_window_and_housekeeping(as_client, as_admin, admin_user):
    tid = new(as_client).data['id']
    as_admin.post(f'{URL}{tid}/status/', {'to': 'resolved', 'note': 'Done.'}, format='json')
    SupportTicket.objects.filter(pk=tid).update(resolved_at=timezone.now() - timedelta(days=8))
    assert as_client.post(f'{URL}{tid}/reply/', {'body': 'Still broken'}, format='json').status_code == 409
    call_command('support_housekeeping')
    assert SupportTicket.objects.get(pk=tid).status == 'closed'


def test_overdue_reminder_sent_once_a_day_and_stats(as_client, admin_user, as_admin):
    tid = new(as_client).data['id']
    SupportTicket.objects.filter(pk=tid).update(due_at=timezone.now() - timedelta(hours=1))
    assert as_admin.get(f'{URL}?overdue=1').status_code == 200
    Notification.objects.all().delete()
    assert services.remind_overdue() == 1 and services.remind_overdue() == 0
    s = as_admin.get('/api/support/stats/').data
    assert s['open'] == 1 and s['overdue'] == 1 and s['unassigned'] == 1
    assert as_client.get('/api/support/stats/').status_code == 403
