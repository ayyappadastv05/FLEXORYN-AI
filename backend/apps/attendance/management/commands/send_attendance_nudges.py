from django.core.management.base import BaseCommand

from apps.attendance.services import send_inactivity_nudges


class Command(BaseCommand):
    help = 'Remind active members (and their trainers) who have not visited for two weeks. Schedule daily.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS(f'Sent {send_inactivity_nudges()} missed-session reminders.'))
