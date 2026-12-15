from django.core.management.base import BaseCommand

from apps.support import services


class Command(BaseCommand):
    help = 'Remind owners of overdue tickets and close resolved tickets that nobody reopened. Schedule daily.'

    def handle(self, *args, **o):
        self.stdout.write(self.style.SUCCESS(f'Reminders sent: {services.remind_overdue()}. Tickets closed: {services.close_stale_resolved()}.'))
