from django.core.management.base import BaseCommand

from apps.wellness.services import send_wellness_reminders


class Command(BaseCommand):
    help = 'Remind members with an active nutrition plan who have logged nothing today. Schedule once in the evening.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS(f'Sent {send_wellness_reminders()} reminders.'))
