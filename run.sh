#!/usr/bin/env bash
# One-command start for macOS / Linux. Needs Python 3.11+ and Node 18+.
# First run: creates a virtual environment, installs everything, builds a demo database (SQLite, no PostgreSQL needed).
# Later runs: just starts the servers. Stop with Ctrl+C.
set -e
cd "$(dirname "$0")"
PY=$(command -v python3 || command -v python)

# Stop any older Flexoryn servers still running: they would keep showing the OLD screens.
for port in 5173 8000; do
  pids=$(lsof -ti "tcp:$port" -sTCP:LISTEN 2>/dev/null || true)
  [ -n "$pids" ] && kill $pids 2>/dev/null || true
done

cd backend
[ -d .venv ] || "$PY" -m venv .venv
. .venv/bin/activate
pip install -q -r requirements.txt
if [ ! -f .env ]; then
  cat > .env <<ENV
DJANGO_DEBUG=true
DJANGO_SECRET_KEY=$(python -c "import secrets;print(secrets.token_urlsafe(50))")
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
CSRF_TRUSTED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
FRONTEND_BASE_URL=http://localhost:5173
USE_SQLITE=1
GEMINI_API_KEY=
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=
ENV
fi
python manage.py migrate --noinput
python manage.py messaging_status || true
[ -f .seeded ] || { python manage.py seed_demo && touch .seeded; }
python manage.py runserver 127.0.0.1:8000 &
API_PID=$!
trap 'kill $API_PID 2>/dev/null' EXIT

cd ../frontend
[ -d node_modules ] || npm install
[ -f .env ] || cp .env.example .env
echo
echo "Open http://localhost:5173  (demo password for every account: FitNexa@Demo2026)"
echo
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
