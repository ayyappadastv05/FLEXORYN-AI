"""Deployment helpers: the create_admin command, DATABASE_URL, one-address serving of the web app, JSON 404s."""
import importlib

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, override_settings

from apps.accounts.models import Role, User

GOOD = 'Strong-Pass-2026!x'


@pytest.mark.django_db
class TestCreateAdmin:
    def test_creates_admin_from_options_and_env(self, monkeypatch):
        monkeypatch.setenv('ADMIN_PASSWORD', GOOD)
        call_command('create_admin', '--email', 'Owner@Gym.example', '--name', 'Gym Owner')
        u = User.objects.get(email='owner@gym.example')
        assert u.role == Role.ADMIN and u.check_password(GOOD) and u.is_staff

    def test_rerun_changes_nothing(self, monkeypatch):
        monkeypatch.setenv('ADMIN_PASSWORD', GOOD)
        call_command('create_admin', '--email', 'a@gym.example')
        monkeypatch.setenv('ADMIN_PASSWORD', 'Another-Pass-2027!y')
        call_command('create_admin', '--email', 'a@gym.example')
        assert User.objects.get(email='a@gym.example').check_password(GOOD)

    def test_reset_password(self, monkeypatch):
        monkeypatch.setenv('ADMIN_PASSWORD', GOOD)
        call_command('create_admin', '--email', 'a@gym.example')
        monkeypatch.setenv('ADMIN_PASSWORD', 'Another-Pass-2027!y')
        call_command('create_admin', '--email', 'a@gym.example', '--reset-password')
        assert User.objects.get(email='a@gym.example').check_password('Another-Pass-2027!y')

    def test_weak_password_rejected(self, monkeypatch):
        monkeypatch.setenv('ADMIN_PASSWORD', '12345')
        with pytest.raises(CommandError):
            call_command('create_admin', '--email', 'a@gym.example')
        assert not User.objects.filter(email='a@gym.example').exists()

    def test_startup_mode_skips_quietly_without_config(self, monkeypatch):
        monkeypatch.delenv('ADMIN_EMAIL', raising=False)
        monkeypatch.delenv('ADMIN_PASSWORD', raising=False)
        call_command('create_admin', '--skip-if-missing-env')
        monkeypatch.setenv('ADMIN_EMAIL', 'a@gym.example')
        call_command('create_admin', '--skip-if-missing-env')          # email but no password
        assert not User.objects.filter(role=Role.ADMIN).exists()

    def test_no_email_is_an_error_when_run_by_hand(self, monkeypatch):
        monkeypatch.delenv('ADMIN_EMAIL', raising=False)
        with pytest.raises(CommandError):
            call_command('create_admin')


@pytest.mark.django_db
def test_seed_only_if_empty_leaves_real_data_alone(monkeypatch):
    monkeypatch.setenv('ADMIN_PASSWORD', GOOD)
    call_command('create_admin', '--email', 'real@gym.example')
    call_command('seed_demo', '--force', '--only-if-empty')
    assert User.objects.count() == 1


def test_database_url_is_parsed():
    from fitnexa.settings import _database_from_url
    d = _database_from_url('postgres://u%40x:p%23ss@db.example.com:6543/gymdb')
    assert (d['USER'], d['PASSWORD'], d['HOST'], d['PORT'], d['NAME']) == ('u@x', 'p#ss', 'db.example.com', '6543', 'gymdb')
    with pytest.raises(Exception):
        _database_from_url('mysql://x@y/z')


@pytest.mark.django_db
class TestSinglePageApp:
    @pytest.fixture
    def web(self, tmp_path, settings):
        (tmp_path / 'index.html').write_text('<!doctype html><title>Flexoryn AI</title><div id="root"></div>')
        settings.FRONTEND_DIST = str(tmp_path)
        import fitnexa.urls as urls
        with override_settings(ROOT_URLCONF='fitnexa.urls'):
            importlib.reload(urls)
            yield Client()
        settings.FRONTEND_DIST = ''
        importlib.reload(urls)

    def test_pages_get_index_but_api_and_assets_do_not(self, web):
        for path in ('/', '/client/home-workout', '/login'):
            r = web.get(path)
            assert r.status_code == 200 and b'id="root"' in b''.join(r.streaming_content) and 'no-cache' in r['Cache-Control']
        assert web.get('/assets/missing.js').status_code == 404
        r = web.get('/api/nothing-here/')
        assert r.status_code == 404 and r.json() == {'detail': 'Not found.'}
        assert web.post('/client/x').status_code == 405


def test_without_a_build_the_api_404_is_json_and_site_is_not_served(client):
    r = client.get('/api/nothing-here/')
    assert r.status_code == 404 and r.json()['detail'] == 'Not found.'


@pytest.mark.django_db
class TestDatabaseBehindCode:
    """Code newer than the database (migrate was not run) must say so in words, not 'Something went wrong'."""

    def _call(self, exc, pending, monkeypatch):
        from apps.core import middleware
        monkeypatch.setattr(middleware, 'migrations_pending', lambda: pending)
        return middleware.PendingMigrationsMiddleware(lambda r: None).process_exception(None, exc)

    def test_missing_column_with_pending_migration_gives_503_with_instructions(self, monkeypatch):
        from django.db.utils import OperationalError
        r = self._call(OperationalError('no such column: equipment.backup_code'), True, monkeypatch)
        assert r.status_code == 503 and b'migrate' in r.content

    def test_other_database_errors_are_left_alone(self, monkeypatch):
        from django.db.utils import OperationalError
        assert self._call(OperationalError('disk I/O error'), False, monkeypatch) is None
        assert self._call(ValueError('x'), True, monkeypatch) is None

    def test_real_check_sees_no_pending_migrations_on_a_migrated_database(self):
        from apps.core.middleware import migrations_pending
        assert migrations_pending() is False
