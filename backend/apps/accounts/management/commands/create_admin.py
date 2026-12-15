"""Create (or reset) the first administrator on a real server, where seed_demo must never run.

    python manage.py create_admin --email owner@yourgym.com --name "Gym Owner"        (asks for the password)
    ADMIN_EMAIL=... ADMIN_PASSWORD=... ADMIN_NAME=... python manage.py create_admin   (no questions, for deploy scripts)

Safe to run again: with the same email it only does something if --reset-password is given.
"""
import getpass
import os

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import Role, User


class Command(BaseCommand):
    help = 'Create the first administrator account (idempotent). Reads ADMIN_EMAIL, ADMIN_PASSWORD and ADMIN_NAME when no options are given.'

    def add_arguments(self, parser):
        parser.add_argument('--email', default=os.environ.get('ADMIN_EMAIL', ''))
        parser.add_argument('--name', default=os.environ.get('ADMIN_NAME', 'Gym Admin'))
        parser.add_argument('--reset-password', action='store_true', help='Change the password of an existing account')
        parser.add_argument('--skip-if-missing-env', action='store_true', help='Do nothing (no error) when no email is configured; used by the container start-up script')

    def handle(self, *args, **o):
        email = (o['email'] or '').strip().lower()
        if not email:
            if o['skip_if_missing_env']:
                return
            raise CommandError('Give --email or set ADMIN_EMAIL.')
        existing = User.objects.filter(email=email).first()
        if existing and not o['reset_password']:
            self.stdout.write(f'{email} already exists (role {existing.role}); nothing changed.')
            return
        password = os.environ.get('ADMIN_PASSWORD') or ''
        if not password:
            if o['skip_if_missing_env']:
                self.stdout.write('ADMIN_EMAIL is set but ADMIN_PASSWORD is not; skipped creating the administrator.')
                return
            password = getpass.getpass('Password: ')
            if password != getpass.getpass('Password (again): '):
                raise CommandError('The passwords did not match.')
        try:
            validate_password(password, user=User(email=email, full_name=o['name']))
        except ValidationError as e:
            raise CommandError('Password rejected: ' + ' '.join(e.messages))
        if existing:
            existing.set_password(password)
            existing.must_change_password = False
            existing.save(update_fields=['password', 'must_change_password'])
            self.stdout.write(f'Password changed for {email}.')
            return
        user = User.objects.create_superuser(email=email, password=password, full_name=o['name'])
        user.email_verified = True
        user.save(update_fields=['email_verified'])
        self.stdout.write(f'Administrator created: {email} (role {Role.ADMIN}).')
