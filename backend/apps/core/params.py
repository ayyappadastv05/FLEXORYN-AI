"""Small helpers for reading query-string values safely, so junk input gives a clean 400 instead of a server error."""
from rest_framework.exceptions import ValidationError


def int_param(request, name, required=False):
    """The query parameter `name` as a positive integer, or None when absent. Anything else is a 400."""
    raw = request.query_params.get(name)
    if raw in (None, ''):
        if required:
            raise ValidationError({name: 'This is required.'})
        return None
    raw = str(raw).strip()
    if not raw.isdigit() or not 0 < int(raw) < 2**31:
        raise ValidationError({name: 'Enter a valid number.'})
    return int(raw)


def client_param(request, required=False):
    return int_param(request, 'client', required)
