"""Check the email (SMTP) set-up. Usage:

    python manage.py test_email --to you@example.com      sends a real test message
    python manage.py test_email --connect-only             only connects and signs in, sends nothing
"""
from django.conf import settings
from django.core.mail import EmailMultiAlternatives, get_connection
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.otp_delivery import _html, diagnose


def _mask(value):
    if not value:
        return '(not set)'
    return value[:2] + '***' + value[-6:] if '@' in value else value[:1] + '***'


class Command(BaseCommand):
    help = 'Sends a test message (or only opens the SMTP connection) with the current email settings and explains any failure.'

    def add_arguments(self, parser):
        parser.add_argument('--to', help='Address that receives the test message.')
        parser.add_argument('--connect-only', action='store_true', help='Connect and sign in, but send nothing.')

    def handle(self, *args, **opts):
        s = settings
        mode = 'Brevo HTTPS API (port 443)' if s.EMAIL_IS_BREVO else 'SMTP' if s.EMAIL_IS_SMTP else f'NOT SMTP ({s.EMAIL_BACKEND.rsplit(".", 2)[-2]}), so nothing leaves this computer'
        self.stdout.write(f'Mode      : {mode}')
        if s.EMAIL_IS_SMTP:
            security = 'SSL (implicit)' if s.EMAIL_USE_SSL else 'STARTTLS' if s.EMAIL_USE_TLS else 'none (not safe outside a private network)'
            self.stdout.write(f'Server    : {s.EMAIL_HOST}:{s.EMAIL_PORT}  security: {security}  timeout: {s.EMAIL_TIMEOUT}s')
            self.stdout.write(f'Login     : {_mask(s.EMAIL_HOST_USER)}   password: {"set" if s.EMAIL_HOST_PASSWORD else "(not set)"}')
        self.stdout.write(f'From      : {s.DEFAULT_FROM_EMAIL}')
        if not (s.EMAIL_IS_SMTP or s.EMAIL_IS_BREVO):
            self.stdout.write(self.style.WARNING('Set EMAIL_HOST, EMAIL_HOST_USER and EMAIL_HOST_PASSWORD in backend/.env to send real email. See docs/EMAIL_SMTP_SETUP.md.'))
        try:
            connection = get_connection(fail_silently=False)
            connection.open()
            self.stdout.write(self.style.SUCCESS('Connection: OK' + (' (signed in)' if s.EMAIL_HOST_USER and s.EMAIL_IS_SMTP else '')))
            if opts['connect_only']:
                connection.close()
                return
            if not opts['to']:
                raise CommandError('Add --to you@example.com to send a test message, or use --connect-only.')
            message = EmailMultiAlternatives('Flexoryn AI email test', 'Your Flexoryn AI email settings work. Codes will arrive like this.',
                                             s.DEFAULT_FROM_EMAIL, [opts['to']], connection=connection)
            message.attach_alternative(_html('123456', 'login'), 'text/html')
            message.send(fail_silently=False)
            connection.close()
        except CommandError:
            raise
        except Exception as exc:
            raise CommandError(f'FAILED: {diagnose(exc)}') from exc
        self.stdout.write(self.style.SUCCESS(f'Sent to {opts["to"]}. Check the inbox and the spam folder.' if (s.EMAIL_IS_SMTP or s.EMAIL_IS_BREVO) else f'Printed above for {opts["to"]} (console mode).'))
