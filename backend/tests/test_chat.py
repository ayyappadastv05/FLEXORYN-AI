"""Chat between a member and their assigned trainer: only those two can read it, alerts arrive once, and nothing else gets in."""
import pytest

from apps.notifications.models import Notification

pytestmark = pytest.mark.django_db


def send(api, body, **extra):
    return api.post('/api/chat/messages/', {'body': body, **extra}, format='json')


def test_member_and_trainer_can_talk_both_ways(as_client, as_trainer, client_user, trainer_user):
    cid = client_user.client_profile.pk
    assert send(as_client, 'Hi coach, my knee feels fine today.').status_code == 201
    r = as_trainer.get(f'/api/chat/messages/?client={cid}')
    assert r.status_code == 200 and [m['body'] for m in r.data['results']] == ['Hi coach, my knee feels fine today.']
    assert r.data['results'][0]['mine'] is False and r.data['counterpart'] == client_user.full_name
    assert send(as_trainer, 'Great. Add one more set on leg press.', client=cid).status_code == 201
    mine = as_client.get('/api/chat/messages/').data['results']
    assert [m['mine'] for m in mine] == [True, False] and mine[1]['sender_name'] == trainer_user.full_name


def test_alerts_arrive_once_per_conversation_and_clear_when_read(as_client, as_trainer, client_user, trainer_user):
    cid = client_user.client_profile.pk
    send(as_client, 'first'); send(as_client, 'second'); send(as_client, 'third')
    n = Notification.objects.filter(user=trainer_user, category='chat')
    assert n.count() == 1 and n.first().message == 'third' and n.first().link == f'/trainer/messages?client={cid}'
    assert as_trainer.get('/api/chat/unread/').data['unread'] == 3
    assert as_trainer.get('/api/chat/threads/').data[0]['unread'] == 3
    assert as_trainer.post('/api/chat/read/', {'client': cid}, format='json').data['marked'] == 3
    assert as_trainer.get('/api/chat/unread/').data['unread'] == 0 and not Notification.objects.filter(user=trainer_user, category='chat', is_read=False).exists()
    assert as_client.get('/api/chat/messages/').data['results'][0]['read_at'] is not None      # the member can see it was read
    send(as_trainer, 'got it', client=cid)
    assert Notification.objects.filter(user=client_user, category='chat', link='/client/chat').count() == 1
    assert as_client.get('/api/chat/unread/').data['unread'] == 1


def test_polling_returns_only_new_messages(as_client, as_trainer, client_user):
    first = send(as_client, 'one').data['id']
    send(as_client, 'two')
    r = as_trainer.get(f'/api/chat/messages/?client={client_user.client_profile.pk}&after={first}')
    assert [m['body'] for m in r.data['results']] == ['two']


def test_other_people_cannot_read_or_write_the_thread(as_trainer2, as_admin, as_maint, as_client, client_user):
    cid = client_user.client_profile.pk
    send(as_client, 'private words')
    for who in (as_trainer2,):                         # a trainer who is not this member's trainer
        assert who.get(f'/api/chat/messages/?client={cid}').status_code == 403
        assert send(who, 'hello', client=cid).status_code == 403
        assert who.post('/api/chat/read/', {'client': cid}, format='json').status_code == 403
        assert all(t['client'] != cid for t in who.get('/api/chat/threads/').data)
    for who in (as_admin, as_maint):                   # admins and technicians never read chats
        assert who.get(f'/api/chat/messages/?client={cid}').status_code == 403
        assert send(who, 'hello', client=cid).status_code == 403
        assert who.get('/api/chat/threads/').status_code == 403


def test_trainer_must_name_a_real_assigned_client(as_trainer):
    assert as_trainer.get('/api/chat/messages/').status_code == 400
    assert send(as_trainer, 'hi', client=999999).status_code == 404


def test_message_rules(as_client):
    assert send(as_client, '   ').status_code == 400
    assert send(as_client, 'x' * 1001).status_code == 400
    assert send(as_client, 'ok\x07 text').data['body'] == 'ok text'                   # control characters are removed
    r = send(as_client, '<script>alert(1)</script>')                                        # stored as plain text; the page shows it as text
    assert r.status_code == 201 and r.data['body'] == '<script>alert(1)</script>'


def test_member_without_a_trainer_gets_a_clear_message(as_client, client_user):
    client_user.client_profile.assigned_trainer = None
    client_user.client_profile.save()
    r = send(as_client, 'hello?')
    assert r.status_code == 409 and 'trainer' in str(r.data).lower()
    assert as_client.get('/api/chat/threads/').data == []


def test_new_trainer_starts_with_an_empty_thread(as_client, as_trainer, as_trainer2, client_user, trainer_user, trainer2_user):
    send(as_client, 'for the first trainer only')
    p = client_user.client_profile
    p.assigned_trainer = trainer2_user.trainer_profile
    p.save()
    assert as_trainer2.get(f'/api/chat/messages/?client={p.pk}').data['results'] == []
    assert as_client.get('/api/chat/messages/').data['results'] == []
    assert as_trainer.get(f'/api/chat/messages/?client={p.pk}').status_code == 403


def test_muted_chat_alerts_are_respected(as_client, client_user, trainer_user):
    from apps.notifications.models import NotificationPreference
    NotificationPreference.objects.create(user=trainer_user, muted_categories=['chat'])
    send(as_client, 'hello')
    assert not Notification.objects.filter(user=trainer_user, category='chat').exists()


def test_sending_is_rate_limited_but_reading_is_not(as_client, settings):
    from django.core.cache import cache
    cache.clear()
    codes = [send(as_client, f'm{i}').status_code for i in range(33)]
    assert codes.count(429) >= 1
    assert as_client.get('/api/chat/messages/').status_code == 200


@pytest.mark.parametrize('bad', ['abc', '1.5', '%00', '-1', '99999999999999999999', ''])
def test_malformed_client_id_gives_a_clean_error_not_a_crash(as_trainer, bad):
    for r in (as_trainer.get('/api/chat/messages/', {'client': bad}),
              as_trainer.post('/api/chat/read/', {'client': bad}, format='json')):
        assert r.status_code in (400, 404), (bad, r.status_code)
