"""Assemblage de l'agent : LLM Gemini + outils chargés depuis le serveur MCP."""

import sys
from contextlib import asynccontextmanager

from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools

from src.agent.graph import build_graph
from src.config import PROJECT_ROOT, settings

SERVER_NAME = "support-it"

# Nombre maximum d'étapes du graphe par message : empêche une boucle infinie
# d'appels d'outils (consommation illimitée, OWASP LLM10).
RECURSION_LIMIT = 12


def _rate_limiter() -> InMemoryRateLimiter:
    """Espace les appels au LLM pour rester sous le quota de l'API (15 req/min en offre gratuite).

    Sans lui, une rafale de requêtes déclenche des erreurs 429 ; avec lui, l'agent attend.
    max_bucket_size=1 : pas de rafale, un appel toutes les 60/N secondes au plus.
    """
    return InMemoryRateLimiter(
        requests_per_second=settings.llm_requests_per_minute / 60,
        check_every_n_seconds=0.1,
        max_bucket_size=1,
    )


def get_llm() -> ChatGoogleGenerativeAI:
    if settings.google_api_key is None:
        raise RuntimeError("GOOGLE_API_KEY manquante dans .env")
    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.google_api_key.get_secret_value(),
        temperature=0,  # le plus déterministe possible : même question -> même outil
        max_retries=3,
        timeout=60,
        rate_limiter=_rate_limiter(),
    )


def mcp_connection() -> dict:
    if settings.mcp_transport == "http":
        return {"transport": "streamable_http", "url": settings.mcp_server_url}
    return {
        "transport": "stdio",
        "command": sys.executable,
        "args": ["-m", "src.mcp_server.server"],
        "cwd": str(PROJECT_ROOT),
    }


@asynccontextmanager
async def open_agent(checkpointer=None, interrupt_before=None, llm=None):
    """Ouvre UNE session MCP pour toute la durée de vie de l'agent et renvoie le graphe.

    Sans session persistante, l'adaptateur ouvrirait une connexion (voire lancerait un
    processus en stdio) à chaque appel d'outil.
    """
    client = MultiServerMCPClient({SERVER_NAME: mcp_connection()})
    async with client.session(SERVER_NAME) as session:
        tools = await load_mcp_tools(session)
        yield build_graph(llm or get_llm(), tools, checkpointer=checkpointer, interrupt_before=interrupt_before)


def run_config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}, "recursion_limit": RECURSION_LIMIT}
