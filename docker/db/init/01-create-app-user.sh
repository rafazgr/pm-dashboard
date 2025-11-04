#!/usr/bin/env bash
set -euo pipefail


psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
  DO \$\$
  BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '${APP_DB_USER}') THEN
      CREATE ROLE ${APP_DB_USER} LOGIN PASSWORD '${APP_DB_PASSWORD}';
    END IF;
  END
  \$\$;

  -- Permisos base en la base de datos de la app
  GRANT CONNECT ON DATABASE ${POSTGRES_DB} TO ${APP_DB_USER};
  ALTER DATABASE ${POSTGRES_DB} OWNER TO ${POSTGRES_USER};

  -- Permisos en esquema público
  \connect ${POSTGRES_DB}
  GRANT USAGE ON SCHEMA public TO ${APP_DB_USER};
  ALTER SCHEMA public OWNER TO ${POSTGRES_USER};

  -- Permisos de tablas/secuencias futuras por defecto
  ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO ${APP_DB_USER};
  ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO ${APP_DB_USER};
EOSQL
