#!/bin/sh
set -eu

mkdir -p "${PRIVATE_MEDIA_ROOT:-/tmp/sadir-private-media}"
python manage.py migrate --noinput
python manage.py collectstatic --noinput
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-10000}" --workers 1 --timeout 120
