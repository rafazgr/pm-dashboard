FROM postgres:16-alpine

ENV TZ=${TZ:-UTC}

COPY init /docker-entrypoint-initdb.d

RUN chmod -R 755 /docker-entrypoint-initdb.d
