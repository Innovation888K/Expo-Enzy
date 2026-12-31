#!/bin/sh
# Wait for the database and bring the schema up to date, then hand over to the
# container command. Data itself is loaded once by load_atlas, not on every
# boot: a restart must not re-import 3.5M rows.
set -e

echo "waiting for postgres at ${POSTGRES_HOST:-db}:${POSTGRES_PORT:-5432}"
python - <<'PY'
import os
import sys
import time

import psycopg

for attempt in range(60):
    try:
        psycopg.connect(
            host=os.environ.get('POSTGRES_HOST', 'db'),
            port=os.environ.get('POSTGRES_PORT', '5432'),
            dbname=os.environ.get('POSTGRES_DB', 'atlas'),
            user=os.environ.get('POSTGRES_USER', 'atlas'),
            password=os.environ.get('POSTGRES_PASSWORD', ''),
            connect_timeout=3,
        ).close()
        sys.exit(0)
    except psycopg.OperationalError:
        time.sleep(2)
sys.exit('postgres did not become reachable in 120s')
PY

python manage.py migrate --noinput
python manage.py collectstatic --noinput --clear

if [ "${LOAD_DATA_ON_BOOT:-0}" = "1" ]; then
    echo "LOAD_DATA_ON_BOOT=1: importing the published snapshot"
    python manage.py load_atlas --truncate
fi

exec "$@"
