#!/bin/sh
set -e

: "${BACKEND_URL:=http://backend:8000}"
: "${ADMIN_USER:=admin}"
: "${ADMIN_PASSWORD:=iaa-admin-2026}"

# Generate basic-auth password file from env vars
htpasswd -bc /etc/nginx/.htpasswd "$ADMIN_USER" "$ADMIN_PASSWORD"

envsubst '${BACKEND_URL}' < /etc/nginx/templates/default.conf.template > /etc/nginx/conf.d/default.conf

exec nginx -g 'daemon off;'
