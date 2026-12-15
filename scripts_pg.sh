#!/usr/bin/env bash
# Start the local development PostgreSQL cluster used in the build sandbox (port 5433).
PGBIN=$(ls -d /usr/lib/postgresql/*/bin | head -1)
su postgres -c "$PGBIN/pg_isready -h 127.0.0.1 -p 5433" >/dev/null 2>&1 && exit 0
rm -f /var/lib/postgresql/fitnexa16/postmaster.pid
su postgres -c "$PGBIN/pg_ctl -D /var/lib/postgresql/fitnexa16 -o '-p 5433 -c listen_addresses=127.0.0.1' -l /var/lib/postgresql/fitnexa16.log -w start"
