#!/bin/sh
set -e

echo "Waiting for postgres..."
until python3 -c "
import os, psycopg2
psycopg2.connect(os.environ['DATABASE_URL'].replace('postgres://', 'postgresql://'))
" 2>/dev/null; do
  sleep 1
done
echo "Postgres is up."

python3 manage.py migrate --noinput
python3 manage.py collectstatic --noinput

# Pass credentials through the process environment rather than interpolating
# them into Python source code. This keeps quotes/special characters in
# passwords from becoming executable code during container startup.
if [ -n "${DJANGO_SUPERUSER_EMAIL:-}" ]; then
  python3 manage.py shell <<'PY'
import os
from apps.users.infrastructure.django.models import User

email = os.environ["DJANGO_SUPERUSER_EMAIL"]
username = os.environ.get("DJANGO_SUPERUSER_USERNAME", "")
password = os.environ.get("DJANGO_SUPERUSER_PASSWORD", "")

if not User.objects.filter(email=email).exists():
    if not username or not password:
        raise SystemExit(
            "DJANGO_SUPERUSER_USERNAME and DJANGO_SUPERUSER_PASSWORD "
            "are required when DJANGO_SUPERUSER_EMAIL is set."
        )
    User.objects.create_superuser(
        email=email,
        username=username,
        password=password,
    )
PY
fi

# Daphne (an ASGI server), not Gunicorn: the production server must support
# WebSocket upgrades end to end for Django Channels chat.
exec daphne -b 0.0.0.0 -p 8000 config.asgi:application
