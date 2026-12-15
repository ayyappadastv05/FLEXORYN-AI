from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = 'apps.core'
    label = 'core'

    def ready(self):
        from .api_docs import document
        document()   # attach OpenAPI descriptions to the hand-written APIViews (no behaviour change)
