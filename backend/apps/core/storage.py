from django.conf import settings
from django.core.files.storage import FileSystemStorage


def private_storage():
    """Sensitive files live outside MEDIA_ROOT, so no URL exists for them. They are only ever read through an authenticated API view."""
    return FileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT)
