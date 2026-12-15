#!/usr/bin/env bash
# Start PostgreSQL + Django (:8000) + Vite (:5173) for local testing in the build sandbox. Logs in /tmp/fitnexa-*.log
ROOT="$(cd "$(dirname "$0")" && pwd)"
bash "$ROOT/scripts_pg.sh"
PY=$(ls "$ROOT"/backend/.venv/bin/python 2>/dev/null || which python3)
cd "$ROOT/backend"
curl -sf http://127.0.0.1:8000/api/health/ >/dev/null || (nohup "$PY" manage.py runserver 127.0.0.1:8000 --noreload >/tmp/fitnexa-django.log 2>&1 &)
cd "$ROOT/frontend"
curl -sf http://127.0.0.1:5173/ >/dev/null || (nohup npx vite --host 127.0.0.1 --port 5173 >/tmp/fitnexa-vite.log 2>&1 &)
for i in $(seq 1 40); do
  curl -sf http://127.0.0.1:8000/api/health/ >/dev/null && curl -sf http://127.0.0.1:5173/ >/dev/null && { echo "stack up: api :8000, web :5173"; exit 0; }
  sleep 1
done
echo "stack failed"; tail -5 /tmp/fitnexa-django.log /tmp/fitnexa-vite.log; exit 1
