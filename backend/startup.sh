#!/usr/bin/env bash
# Start-up command for any host (Docker, Render, Railway, Fly, Azure App Service):  bash startup.sh
# Every step is safe to repeat, so restarting or redeploying never damages data.
set -e
python manage.py collectstatic --noinput
python manage.py migrate --noinput                       # also refreshes the Home Workout exercise list
python manage.py load_exercise_library                   # starter gym exercise library
# Demonstration data for a viewing or a viva: set SEED_DEMO=true (and DEMO_MODE=true to show the one-tap demo sign-in buttons).
# It only runs when the database has no accounts at all, so it can never touch a gym's real data.
if [ "${SEED_DEMO:-false}" = "true" ]; then python manage.py seed_demo --force --only-if-empty; fi
# First administrator: set ADMIN_EMAIL and ADMIN_PASSWORD (and ADMIN_NAME) once; later restarts leave the account alone.
python manage.py create_admin --skip-if-missing-env
exec gunicorn fitnexa.wsgi --bind=0.0.0.0:${PORT:-8000} --workers=${WEB_CONCURRENCY:-1} --threads=${WEB_THREADS:-2} --worker-class=gthread --timeout=120 --access-logfile -
