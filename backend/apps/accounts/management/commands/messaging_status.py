"""Prints, without any network call, whether sign-in codes will really be emailed or only printed in this window. The run scripts call it at every start."""
from django.conf import settings
from django.core.management.base import BaseCommand

from apps.accounts.otp_delivery import is_live


class Command(BaseCommand):
    help = 'Shows whether email codes are really sent or only printed in this window.'

    def handle(self, *args, **opts):
        if is_live():
            self.stdout.write(self.style.SUCCESS(f'Email codes : REAL, sent through {settings.EMAIL_HOST} as {settings.EMAIL_HOST_USER or settings.DEFAULT_FROM_EMAIL}'))
        else:
            self.stdout.write(self.style.WARNING('Email codes : NOT SET UP. Codes only appear in this window. Copy backend/messaging.env.example to backend/messaging.env and fill it in.'))
