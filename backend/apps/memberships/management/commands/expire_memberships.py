from django.core.management.base import BaseCommand

from apps.memberships.services import run_membership_housekeeping


class Command(BaseCommand):
    help = 'Mark lapsed memberships as expired and send expiry reminders. Schedule daily (cron, Azure WebJob or similar).'

    def handle(self, *args, **options):
        r = run_membership_housekeeping()
        self.stdout.write(self.style.SUCCESS(f"Expired {r['expired']} memberships, sent {r['reminded']} reminders."))
