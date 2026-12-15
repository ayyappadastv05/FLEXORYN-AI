from django.core.management.base import BaseCommand

from apps.workouts.library import load_library


class Command(BaseCommand):
    help = 'Load or refresh the starter exercise library and curated alternative relations (safe to run repeatedly).'

    def handle(self, *args, **options):
        made, pairs = load_library()
        self.stdout.write(self.style.SUCCESS(f'Exercise library ready: {made} new exercises, {pairs} new alternative relations.'))
