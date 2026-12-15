#!/usr/bin/env bash
# Starts the Flexoryn AI API so an Android phone on the SAME Wi-Fi can use it. Run ./run.sh once first (it sets up the database).
set -e
cd "$(dirname "$0")/backend"
source .venv/bin/activate
IP=$(python -c "import socket;s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.connect(('8.8.8.8',80));print(s.getsockname()[0])")
echo
echo "=============================================================="
echo "  In the Flexoryn AI app, type this server address:"
echo "       http://$IP:8000"
echo "=============================================================="
echo
export DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1,$IP"
python manage.py runserver 0.0.0.0:8000
