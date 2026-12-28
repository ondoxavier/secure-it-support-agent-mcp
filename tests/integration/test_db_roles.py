"""Phase 1 : prouve que chaque rôle PostgreSQL ne peut faire QUE ce qu'on lui autorise.

Prérequis : `docker compose up -d postgres`.
Chaque test s'exécute dans une transaction annulée à la fin : la base n'est pas modifiée.
"""

import time
import uuid

import psycopg
import pytest
from psycopg import errors

from src.database.connection import connect

pytestmark = pytest.mark.integration

# Une écriture du rôle lecteur peut être bloquée par deux barrières différentes :
# le mode lecture seule (ReadOnlySqlTransaction) ou l'absence de droits (InsufficientPrivilege).
BLOCKED = (errors.InsufficientPrivilege, errors.ReadOnlySqlTransaction)


_db_unreachable: str | None = None  # mémorise l'échec pour ne pas réessayer à chaque test


def _connect_or_skip(role):
    global _db_unreachable
    if _db_unreachable:
        pytest.skip(_db_unreachable)
    try:
        return connect(role)
    except psycopg.OperationalError as exc:
        _db_unreachable = f"PostgreSQL injoignable ({exc.__class__.__name__}) : lancer `docker compose up -d postgres`"
        pytest.skip(_db_unreachable)


@pytest.fixture
def reader():
    conn = _connect_or_skip("reader")
    yield conn
    conn.rollback()
    conn.close()


@pytest.fixture
def writer():
    conn = _connect_or_skip("writer")
    yield conn
    conn.rollback()  # aucun ticket de test n'est conservé
    conn.close()


# --------------------------------------------------------------------------
# mcp_reader : SELECT sur incidents, rien d'autre
# --------------------------------------------------------------------------

def test_reader_can_read_incidents(reader):
    count = reader.execute("SELECT count(*) FROM incidents").fetchone()[0]
    assert count == 50


@pytest.mark.parametrize("sql", [
    "INSERT INTO incidents (title, description, category, severity, service) "
    "VALUES ('x', 'x', 'other', 'low', 'x')",
    "UPDATE incidents SET status = 'closed'",
    "DELETE FROM incidents",
    "TRUNCATE incidents",
    "DROP TABLE incidents",
])
def test_reader_cannot_write(reader, sql):
    with pytest.raises(BLOCKED):
        reader.execute(sql)


@pytest.mark.parametrize("sql", [
    "DELETE FROM incidents",
    "DROP TABLE incidents",
    "CREATE TEMP TABLE pirate (x int)",
])
def test_reader_blocked_by_grants_even_without_read_only_mode(reader, sql):
    """Un attaquant peut désactiver le mode lecture seule pour sa transaction :
    les GRANT doivent quand même bloquer l'écriture (défense en profondeur)."""
    reader.execute("SET TRANSACTION READ WRITE")
    with pytest.raises(errors.InsufficientPrivilege):
        reader.execute(sql)


@pytest.mark.parametrize("sql", [
    "SELECT * FROM tickets",
    "SELECT * FROM pg_authid",  # table système des mots de passe
])
def test_reader_cannot_read_outside_incidents(reader, sql):
    with pytest.raises(errors.InsufficientPrivilege):
        reader.execute(sql)


def test_reader_long_query_is_cancelled(reader):
    """Attaque A08 (déni de service) : le statement_timeout de 5 s coupe la requête."""
    start = time.monotonic()
    with pytest.raises(errors.QueryCanceled):
        reader.execute("SELECT pg_sleep(30)")
    assert time.monotonic() - start < 10


# --------------------------------------------------------------------------
# mcp_ticket_writer : INSERT sur tickets (colonnes de contenu), rien d'autre
# --------------------------------------------------------------------------

def _insert_ticket(conn, nonce=None):
    return conn.execute(
        """INSERT INTO tickets (title, description, category, priority, approved_by, approval_nonce)
           VALUES (%s, %s, %s, %s, %s, %s)
           RETURNING id, status, created_at""",
        ("Écran noir", "L'écran reste noir depuis ce matin.", "hardware", "medium",
         "test-approver", nonce or uuid.uuid4().hex),
    ).fetchone()


def test_writer_can_create_ticket(writer):
    ticket_id, status, created_at = _insert_ticket(writer)
    assert ticket_id > 0 and status == "new" and created_at is not None


def test_same_approval_nonce_cannot_be_used_twice(writer):
    """Usage unique du jeton d'approbation, garanti par la base (contrainte UNIQUE)."""
    _insert_ticket(writer, nonce="nonce-unique")
    with pytest.raises(errors.UniqueViolation):
        _insert_ticket(writer, nonce="nonce-unique")


@pytest.mark.parametrize("sql", [
    "SELECT * FROM incidents",
    "SELECT description FROM tickets",          # droits SELECT limités à id/status/created_at
    "UPDATE tickets SET priority = 'critical'",
    "DELETE FROM tickets",
    "INSERT INTO tickets (id, title, description, category, priority, approved_by, approval_nonce) "
    "VALUES (999, 'titre', 'description longue', 'other', 'low', 'x', 'y')",  # id forcé
    "INSERT INTO incidents (title, description, category, severity, service) "
    "VALUES ('x', 'x', 'other', 'low', 'x')",
])
def test_writer_cannot_do_anything_else(writer, sql):
    with pytest.raises(errors.InsufficientPrivilege):
        writer.execute(sql)


def test_database_rejects_invalid_ticket_values(writer):
    """Dernière barrière : même si la validation Python est contournée, la base refuse."""
    with pytest.raises(errors.InvalidTextRepresentation):
        writer.execute(
            "INSERT INTO tickets (title, description, category, priority, approved_by, approval_nonce) "
            "VALUES ('titre ok', 'description ok', 'other', 'super-urgent', 'x', 'n1')"
        )
