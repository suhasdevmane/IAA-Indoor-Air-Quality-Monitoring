FROM nginx:alpine

RUN apk add --no-cache gettext apache2-utils

COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

COPY static /usr/share/nginx/html

ENTRYPOINT ["/docker-entrypoint.sh"]
