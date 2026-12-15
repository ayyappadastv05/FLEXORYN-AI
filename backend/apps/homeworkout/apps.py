from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _sync(sender, **kwargs):
    from .services import sync_catalog
    sync_catalog()


class HomeWorkoutConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.homeworkout'
    verbose_name = 'Flexoryn Home'

    def ready(self):
        post_migrate.connect(_sync, sender=self)   # keep the exercise list and thresholds in line with catalog.py after every migrate
