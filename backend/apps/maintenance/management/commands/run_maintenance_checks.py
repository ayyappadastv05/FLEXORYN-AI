from django.core.management.base import BaseCommand

from apps.maintenance.risk import assess_all
from apps.maintenance.services import generate_due_tasks


class Command(BaseCommand):
    help = 'Create due preventive tasks and refresh equipment risk scores. Schedule daily.'

    def handle(self, *args, **options):
        tasks = generate_due_tasks()
        results = assess_all(create_alerts=True)
        high = sum(1 for r in results if r.level == 'high')
        self.stdout.write(self.style.SUCCESS(f'{len(tasks)} preventive tasks created, {len(results)} machines scored, {high} high risk.'))
