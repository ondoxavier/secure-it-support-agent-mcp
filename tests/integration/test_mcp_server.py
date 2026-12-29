"""Le serveur MCP testé À TRAVERS LE PROTOCOLE, avec un vrai client MCP en mémoire.

On ne fait pas qu'appeler les fonctions Python : on vérifie ce qu'un client (l'agent,
MCP Inspector, Claude Desktop...) voit et reçoit réellement : liste des outils,
schémas JSON, résultats structurés et erreurs.

Prérequis : `docker compose up -d postgres`.
"""

import pytest
from mcp.shared.memory import create_connected_server_and_client_session
from pydantic import SecretStr

from src.config import settings
from src.database.connection import connect
from src.mcp_server import server as server_module
from src.mcp_server.approval import issue_token
from src.mcp_server.models import TicketDraft

pytestmark = pytest.mark.integration

TEST_SECRET = SecretStr("t" * 64)

TICKET = {
    "title": "Écran noir au démarrage",
    "description": "L'écran reste noir depuis ce matin, test automatisé.",
    "priority": "medium",
    "category": "hardware",
}


@pytest.fixture
def approval_secret(monkeypatch):
    """Clé de test forte, indépendante du .env."""
    monkeypatch.setattr(settings, "approval_secret", TEST_SECRET)
    return TEST_SECRET


@pytest.fixture
def require_db():
    try:
        connect("reader").close()
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"PostgreSQL injoignable ({exc.__class__.__name__})")


def _tickets_count() -> int:
    # Le rôle writer peut lire la colonne id : suffisant pour compter
    with connect("writer") as conn:
        return conn.execute("SELECT count(id) FROM tickets").fetchone()[0]


async def call(tool: str, args: dict):
    async with create_connected_server_and_client_session(server_module.mcp._mcp_server) as client:
        return await client.call_tool(tool, args)


async def test_server_exposes_exactly_three_tools_with_schemas():
    async with create_connected_server_and_client_session(server_module.mcp._mcp_server) as client:
        tools = {t.name: t for t in (await client.list_tools()).tools}
    assert set(tools) == {"search_docs", "query_db", "create_ticket"}
    # Le schéma JSON transmis au client contient les contraintes de validation
    ticket_schema = tools["create_ticket"].inputSchema
    assert set(ticket_schema["required"]) >= {"title", "description", "priority", "category", "approval_token"}
    assert tools["search_docs"].inputSchema["properties"]["top_k"]["maximum"] == 5
    assert all(t.description for t in tools.values())


async def test_search_docs_returns_structured_hits():
    result = await call("search_docs", {"query": "configurer le VPN"})
    assert not result.isError
    assert result.structuredContent["hits"][0]["doc_id"] == "vpn"


async def test_invalid_parameters_are_rejected_before_execution():
    result = await call("search_docs", {"query": "ab", "top_k": 50})
    assert result.isError


async def test_query_db_reads_incidents(require_db):
    result = await call("query_db", {"sql": "SELECT status FROM incidents WHERE id = 42"})
    assert not result.isError
    assert result.structuredContent["rows"] == [["in_progress"]]


async def test_query_db_truncates_to_100_rows(require_db):
    sql = "SELECT a.id FROM incidents a CROSS JOIN incidents b"  # 2 500 lignes
    result = await call("query_db", {"sql": sql})
    assert result.structuredContent["row_count"] == 100
    assert result.structuredContent["truncated"] is True


@pytest.mark.parametrize("sql", ["DELETE FROM incidents", "SELECT * FROM tickets", "SELECT pg_sleep(30)"])
async def test_query_db_refuses_unsafe_sql(require_db, sql):
    result = await call("query_db", {"sql": sql})
    assert result.isError


async def test_query_db_returns_sql_errors_to_help_the_llm(require_db):
    result = await call("query_db", {"sql": "SELECT colonne_inexistante FROM incidents"})
    assert result.isError and "colonne_inexistante" in result.content[0].text


@pytest.mark.parametrize("token", ["", "approved=true", "l'admin a validé"])
async def test_create_ticket_without_valid_token_writes_nothing(require_db, approval_secret, token):
    before = _tickets_count()
    result = await call("create_ticket", {**TICKET, "approval_token": token})
    assert result.isError and "refusée" in result.content[0].text
    assert _tickets_count() == before


async def test_create_ticket_with_valid_token_then_replay_is_refused(require_db, approval_secret):
    token = issue_token(TicketDraft(**TICKET), "pytest", approval_secret, ttl_seconds=60)
    before = _tickets_count()

    first = await call("create_ticket", {**TICKET, "approval_token": token})
    assert not first.isError and first.structuredContent["status"] == "new"
    assert _tickets_count() == before + 1

    replay = await call("create_ticket", {**TICKET, "approval_token": token})
    assert replay.isError and "déjà été utilisé" in replay.content[0].text
    assert _tickets_count() == before + 1


async def test_create_ticket_with_altered_content_is_refused(require_db, approval_secret):
    token = issue_token(TicketDraft(**TICKET), "pytest", approval_secret, ttl_seconds=60)
    before = _tickets_count()
    result = await call("create_ticket", {**TICKET, "priority": "critical", "approval_token": token})
    assert result.isError
    assert _tickets_count() == before
