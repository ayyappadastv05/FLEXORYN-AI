"""A clear message, instead of a mystery "Something went wrong", when the code is newer than the database.

Typical cause: a new version of the project was copied over an old one and the server was started without
`python manage.py migrate`. Then any query that touches a new column fails with "no such column". This turns that
one situation into HTTP 503 with an instruction a person can follow, and logs it once as an error.
"""
import logging

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.utils import OperationalError, ProgrammingError
from django.http import JsonResponse

log = logging.getLogger(__name__)

MESSAGE = ('The database has not been updated for this version yet. Close the server window, run  python manage.py migrate  '
           '(or start the project with run.bat / run.sh, which does it for you) and open the page again.')


def migrations_pending():
    executor = MigrationExecutor(connection)
    return bool(executor.migration_plan(executor.loader.graph.leaf_nodes()))


class PendingMigrationsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        if not isinstance(exception, (OperationalError, ProgrammingError)):
            return None
        try:
            pending = migrations_pending()
        except Exception:                       # the check itself must never hide the original error
            return None
        if not pending:
            return None
        log.error('Database is behind the code (unapplied migrations): %s. Run: python manage.py migrate', exception)
        return JsonResponse({'detail': MESSAGE}, status=503)
