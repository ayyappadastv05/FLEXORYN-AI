@echo off
REM One-click start for Windows. Needs Python 3.11+ and Node 18+ on PATH.
REM First run installs everything and builds a demo database (SQLite, no PostgreSQL needed). Close the two windows to stop.
REM Close any older Flexoryn windows still running. They would keep showing the OLD screens.
for %%P in (5173 8000) do for /f "tokens=5" %%I in ('netstat -ano ^| findstr ":%%P " ^| findstr LISTENING') do taskkill /F /PID %%I >nul 2>&1
cd /d "%~dp0backend"
if not exist .venv ( python -m venv .venv || goto :fail )
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt || goto :fail
if not exist .env (
  for /f %%i in ('python -c "import secrets;print(secrets.token_urlsafe(50))"') do set SECRET=%%i
  (
    echo DJANGO_DEBUG=true
    echo DJANGO_SECRET_KEY=%SECRET%
    echo DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
    echo CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
    echo CSRF_TRUSTED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
    echo FRONTEND_BASE_URL=http://localhost:5173
    echo USE_SQLITE=1
    echo GEMINI_API_KEY=
    echo RAZORPAY_KEY_ID=
    echo RAZORPAY_KEY_SECRET=
  ) > .env
)
python manage.py migrate --noinput || goto :fail
python manage.py messaging_status
if not exist .seeded ( python manage.py seed_demo && echo done> .seeded )
start "FitNexa API" cmd /k "call .venv\Scripts\activate.bat && python manage.py runserver 127.0.0.1:8000"

cd /d "%~dp0frontend"
if not exist node_modules ( call npm install || goto :fail )
if not exist .env copy .env.example .env >nul
echo.
echo Opening http://localhost:5173  (demo password for every account: FitNexa@Demo2026)
start "" http://localhost:5173
call npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
goto :eof
:fail
echo.
echo Setup failed. Read the message above, then see docs\INSTALLATION.md
pause
