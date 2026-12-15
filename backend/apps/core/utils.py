from datetime import timedelta

from django.utils import timezone


def client_ip(request):
    if request is None:
        return None
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def today():
    return timezone.localdate()


def days_ago(n):
    return timezone.now() - timedelta(days=n)
