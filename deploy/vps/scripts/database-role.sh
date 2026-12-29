#!/usr/bin/env bash
# Creates or updates the PostgreSQL role of the API and the workers (postgres/roles.sql, ADR-091), with the owner role.
# Called by deploy.sh after the migrations; safe to run again.
source "$(dirname "$0")/lib.sh"

value() { sed -n "s/^$1=//p" env/postgres-app.env | tr -d "'\""; }

if [ "$(value POSTGRES_USER)" != kwaba_app ]; then
  echo "env/postgres-app.env : POSTGRES_USER doit être kwaba_app" >&2
  exit 1
fi
password=$(value POSTGRES_PASSWORD)
# Letters and digits: nothing to escape in SQL, and never the empty or default value of the template
if [[ ! $password =~ ^[A-Za-z0-9]{32,}$ ]]; then
  echo "env/postgres-app.env : POSTGRES_PASSWORD doit avoir au moins 32 lettres et chiffres (openssl rand -hex 32)" >&2
  exit 1
fi

# The password goes through the standard input, never through the arguments of a process. One transaction: all or nothing
# shellcheck disable=SC2016
{ printf "\\\\set app_password '%s'\n" "$password"; cat postgres/roles.sql; } \
  | kwaba_compose exec -T postgres sh -c 'psql -q -1 -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
log "Rôle kwaba_app à jour"
