@echo off
REM Starts the Flexoryn AI API so an Android phone on the SAME Wi-Fi can use it. Run run.bat once first (it sets up the database).
setlocal enabledelayedexpansion
cd /d "%~dp0backend"
call .venv\Scripts\activate.bat
for /f %%i in ('python -c "import socket;s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.connect(('8.8.8.8',80));print(s.getsockname()[0])"') do set IP=%%i
echo.
echo ==============================================================
echo   In the Flexoryn AI app, type this server address:
echo        http://%IP%:8000
echo   If Windows asks about the firewall, choose "Allow".
echo ==============================================================
echo.
set DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,%IP%
python manage.py runserver 0.0.0.0:8000
