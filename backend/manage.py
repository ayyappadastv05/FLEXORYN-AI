#!/usr/bin/env python
import os
import sys

if __name__ == '__main__':
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'fitnexa.settings')
    from django.core.management import execute_from_command_line
    # Development convenience: `python manage.py runserver` first applies any database update that came with a new version
    # (the reloader's child process skips this). Never happens in production (DEBUG is off there; startup.sh runs migrate).
    if len(sys.argv) > 1 and sys.argv[1] == 'runserver' and os.environ.get('RUN_MAIN') != 'true':
        import django
        django.setup()
        from django.conf import settings
        if settings.DEBUG:
            from django.core.management import call_command
            call_command('migrate', interactive=False, verbosity=1)
    execute_from_command_line(sys.argv)
