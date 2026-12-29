-- PostgreSQL role with minimal rights for the application (API, workers, relay, consumer).
--
-- The owner role (the one that created the database) is only used for migrations. The application runs as
-- kwaba_app: read and write rows, nothing else (no creating, altering or dropping a table, no creating a role).
-- If the API is compromised, the attacker can neither destroy the schema nor grant themselves other rights.
--
-- Run by scripts/database-role.sh at every deployment, right after the migrations, with the owner role: safe to run
-- again, and the tables created since are covered. Plain SQL except app_password, given by the script.

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'kwaba_app') THEN
        CREATE ROLE kwaba_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;
    END IF;
END $$;

ALTER ROLE kwaba_app WITH PASSWORD :'app_password';
-- A blocked query must not hold locks forever
ALTER ROLE kwaba_app SET statement_timeout = '30s';
ALTER ROLE kwaba_app SET idle_in_transaction_session_timeout = '60s';

-- Nobody but the owner creates objects in the public schema
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO kwaba_app;

-- Existing tables and sequences
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO kwaba_app;
GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO kwaba_app;

-- Tables and sequences created later by the migrations (run with the owner role)
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO kwaba_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO kwaba_app;

-- Audit log: the application adds rows but can neither change nor delete them
REVOKE UPDATE, DELETE ON activity_entry FROM kwaba_app;

-- Hosts' pre-registration proofs (contrats_preinscription): same rule as the audit log.
REVOKE UPDATE, DELETE ON contrats_preinscription FROM kwaba_app;

-- Ledger of the finance module and its histories (apps.finance): append only. Their triggers already refuse any
-- change or deletion, whoever asks; the rights say the same.
-- Without UPDATE, kwaba_app cannot lock these rows either (SELECT … FOR UPDATE): the code never does.
REVOKE UPDATE, DELETE ON finance_mouvement FROM kwaba_app;
REVOKE UPDATE, DELETE ON finance_parametre_histo FROM kwaba_app;
REVOKE UPDATE, DELETE ON finance_correspondance_histo FROM kwaba_app;
