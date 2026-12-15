"""Consistent JSON error shape: {"detail": "...", "errors": {...}}."""
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    if isinstance(exc, ServiceError):
        return Response({'detail': exc.message}, status=exc.status_code)
    if isinstance(exc, DjangoValidationError):
        from rest_framework.exceptions import ValidationError
        exc = ValidationError(exc.message_dict if hasattr(exc, 'error_dict') else exc.messages)
    response = exception_handler(exc, context)
    if response is None:
        return None
    data = response.data
    if isinstance(data, dict) and 'detail' in data and len(data) == 1:
        return response
    if response.status_code == status.HTTP_400_BAD_REQUEST:
        first = _first_message(data)
        response.data = {'detail': first, 'errors': data}
    return response


def _first_message(data):
    if isinstance(data, dict):
        for key, value in data.items():
            msg = _first_message(value)
            if msg:
                if key in ('non_field_errors', 'detail') or isinstance(key, int):   # an int key is the position of a bad item in a list
                    return msg if key in ('non_field_errors', 'detail') else f'Item {key + 1}: {msg}'
                return f'{str(key).replace("_", " ").capitalize()}: {msg}'
    elif isinstance(data, (list, tuple)):
        for value in data:
            msg = _first_message(value)
            if msg:
                return msg
    elif data:
        return str(data)
    return 'Invalid request.'


class ServiceError(Exception):
    """Raised by service functions for rule violations; views turn it into HTTP 400."""
    status_code = 400

    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.message = message
        if status_code:
            self.status_code = status_code
