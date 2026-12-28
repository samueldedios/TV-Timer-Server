#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Se ejecuta una sola vez, al crear la base. Dos roles: el dueño de las tablas y el del panel,
# que no puede cambiar su estructura ni saltarse la seguridad por filas.
set -eu
psql -v ON_ERROR_STOP=1 -v dueno="$CLAVE_DUENO" -v app="$CLAVE_APP" -U postgres <<'SQL'
CREATE ROLE panel_dueno LOGIN PASSWORD :'dueno';
CREATE ROLE panel_app LOGIN PASSWORD :'app' NOBYPASSRLS;
CREATE DATABASE panel OWNER panel_dueno;
REVOKE CONNECT ON DATABASE panel FROM PUBLIC;
GRANT CONNECT ON DATABASE panel TO panel_app;
\connect panel
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO panel_dueno;
GRANT USAGE ON SCHEMA public TO panel_app;
ALTER DEFAULT PRIVILEGES FOR ROLE panel_dueno IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO panel_app;
ALTER DEFAULT PRIVILEGES FOR ROLE panel_dueno IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO panel_app;
SQL
