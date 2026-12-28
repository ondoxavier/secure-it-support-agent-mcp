#!/bin/bash
# =====================================================================
# 02_roles.sh : rôles applicatifs à MOINDRE PRIVILÈGE
#
# Script shell (et non .sql) car les mots de passe viennent des variables
# d'environnement (.env) : on ne les écrit jamais en dur dans le dépôt.
# Ils sont passés à psql en variables (-v) et insérés avec :'var', qui
# les échappe correctement.
# =====================================================================
set -euo pipefail

psql -v ON_ERROR_STOP=1 \
     --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
     -v db="$POSTGRES_DB" \
     -v reader_pw="$MCP_READER_PASSWORD" \
     -v writer_pw="$MCP_TICKET_WRITER_PASSWORD" <<'EOSQL'

-- 1. On part de zéro : par défaut, PostgreSQL donne des droits au groupe
--    PUBLIC (connexion, tables temporaires...). On les retire.
REVOKE ALL ON DATABASE :"db" FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM PUBLIC;

-- 2. Rôle de lecture, utilisé par l'outil query_db
CREATE ROLE mcp_reader LOGIN PASSWORD :'reader_pw' CONNECTION LIMIT 10;
GRANT CONNECT ON DATABASE :"db" TO mcp_reader;
GRANT USAGE   ON SCHEMA public  TO mcp_reader;
GRANT SELECT  ON incidents      TO mcp_reader;   -- et RIEN d'autre (pas tickets)

-- Ceinture + bretelles : transactions en lecture seule par défaut et
-- requêtes coupées au-delà de 5 s (attaque A08 : déni de service).
-- Attention : un client peut modifier ces réglages pour sa session ;
-- la vraie barrière reste les GRANT ci-dessus.
ALTER ROLE mcp_reader SET default_transaction_read_only = on;
ALTER ROLE mcp_reader SET statement_timeout = '5s';

-- 3. Rôle d'écriture, utilisé UNIQUEMENT par create_ticket
CREATE ROLE mcp_ticket_writer LOGIN PASSWORD :'writer_pw' CONNECTION LIMIT 10;
GRANT CONNECT ON DATABASE :"db" TO mcp_ticket_writer;
GRANT USAGE   ON SCHEMA public  TO mcp_ticket_writer;
-- Droits par COLONNE : il peut renseigner le contenu du ticket, mais pas
-- forcer id, status ou created_at.
GRANT INSERT (title, description, category, priority, approved_by, approval_nonce)
      ON tickets TO mcp_ticket_writer;
-- Nécessaire pour "INSERT ... RETURNING id, status, created_at"
GRANT SELECT (id, status, created_at) ON tickets TO mcp_ticket_writer;
GRANT USAGE ON SEQUENCE tickets_id_seq TO mcp_ticket_writer;
-- Pas de UPDATE, DELETE, ni d'accès à incidents.
ALTER ROLE mcp_ticket_writer SET statement_timeout = '5s';

EOSQL
