#!/bin/bash
set -e

# Base de datos separada para Keycloak dentro del mismo Postgres (solo dev).
# Rol de aplicación SIN superusuario: obligatorio para que Row Level Security
# aplique de verdad (los superusuarios ignoran RLS).
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    CREATE DATABASE keycloak OWNER $POSTGRES_USER;
    CREATE ROLE rhconnect_app LOGIN PASSWORD 'rhconnect_app' NOSUPERUSER NOCREATEDB NOCREATEROLE;
    GRANT CONNECT ON DATABASE $POSTGRES_DB TO rhconnect_app;
    GRANT USAGE ON SCHEMA public TO rhconnect_app;
EOSQL
