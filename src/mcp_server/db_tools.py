"""Accès base des outils query_db et create_ticket (indépendant du protocole MCP)."""

import datetime as dt
from decimal import Decimal
from typing import Any

import psycopg
from psycopg import errors

from src.database.connection import connect
from src.mcp_server.approval import ApprovalClaims
from src.mcp_server.models import QueryResult, TicketCreated, TicketDraft
from src.mcp_server.sql_guard import validate_select

MAX_ROWS = 100


class DatabaseToolError(Exception):
    """Erreur présentable au LLM (sans détail interne sensible)."""


def _to_json(value: Any) -> Any:
    if isinstance(value, (dt.datetime, dt.date)):
        return value.isoformat()
    if isinstance(value, dt.timedelta):
        return f"{value.total_seconds() / 3600:.1f} heures"
    if isinstance(value, Decimal):
        return float(value)
    return value


def run_query(sql: str) -> QueryResult:
    """Valide puis exécute une requête de lecture avec le rôle mcp_reader."""
    safe_sql = validate_select(sql)  # lève UnsafeQueryError si refusée
    try:
        with connect("reader") as conn:
            conn.read_only = True  # transaction READ ONLY côté PostgreSQL
            with conn.cursor() as cur:
                cur.execute(safe_sql)
                columns = [col.name for col in cur.description or []]
                rows = cur.fetchmany(MAX_ROWS + 1)  # +1 pour savoir s'il y a plus de lignes
    except errors.QueryCanceled:
        raise DatabaseToolError("Requête interrompue : délai maximum de 5 secondes dépassé.") from None
    except errors.InsufficientPrivilege:
        raise DatabaseToolError("Accès refusé par la base de données.") from None
    except psycopg.Error as exc:
        # Le message principal de PostgreSQL (ex. « column "x" does not exist ») aide le LLM
        # à corriger sa requête ; on ne renvoie ni la requête ni la configuration.
        message = exc.diag.message_primary or exc.__class__.__name__
        raise DatabaseToolError(f"Erreur SQL : {message}") from None

    truncated = len(rows) > MAX_ROWS
    rows = rows[:MAX_ROWS]
    return QueryResult(
        columns=columns,
        rows=[[_to_json(v) for v in row] for row in rows],
        row_count=len(rows),
        truncated=truncated,
    )


def insert_ticket(ticket: TicketDraft, claims: ApprovalClaims) -> TicketCreated:
    """Insère un ticket DÉJÀ approuvé, avec le rôle mcp_ticket_writer."""
    try:
        with connect("writer") as conn:
            ticket_id, status, created_at = conn.execute(
                # Requête paramétrée : les valeurs ne sont jamais concaténées au SQL
                """INSERT INTO tickets (title, description, category, priority, approved_by, approval_nonce)
                   VALUES (%s, %s, %s, %s, %s, %s)
                   RETURNING id, status, created_at""",
                (ticket.title, ticket.description, ticket.category, ticket.priority,
                 claims.approved_by, claims.nonce),
            ).fetchone()
    except errors.UniqueViolation:
        raise DatabaseToolError("Ce jeton d'approbation a déjà été utilisé.") from None
    except psycopg.Error as exc:
        raise DatabaseToolError(f"Création du ticket impossible : {exc.__class__.__name__}") from None
    return TicketCreated(ticket_id=ticket_id, status=status, created_at=created_at.isoformat())
