#!/bin/bash
# Runs once, when the PostgreSQL volume is empty. Airflow and the warehouse get their own user.
set -euo pipefail
for name in airflow warehouse; do
  psql -v ON_ERROR_STOP=1 -v name="$name" -v password="$POSTGRES_PASSWORD" --username postgres <<'SQL'
create user :"name" with password :'password';
create database :"name" owner :"name";
SQL
done
