"""Configuration centralisée, lue depuis les variables d'environnement / le fichier .env.

Les secrets sont typés `SecretStr` : ils s'affichent '**********' dans les logs,
les tracebacks et les `print`, ce qui évite de les divulguer par accident (OWASP LLM02).
"""

from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    # PostgreSQL
    postgres_db: str = "support_it"
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5433
    mcp_reader_password: SecretStr
    mcp_ticket_writer_password: SecretStr

    # LLM
    google_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    llm_requests_per_minute: int = 14  # quota gratuit Gemini : 15 req/min

    # Validation humaine
    approval_secret: SecretStr | None = None
    approval_token_ttl_seconds: int = 600

    # Serveur MCP
    # Côté agent (client) : "stdio" lance le serveur en sous-processus (dev, tests),
    # "http" se connecte à un serveur déjà démarré (Docker, phase 7).
    mcp_transport: Literal["stdio", "http"] = "stdio"
    mcp_server_url: str = "http://127.0.0.1:8000/mcp"
    mcp_host: str = "127.0.0.1"  # adresse d'écoute du serveur en mode HTTP
    mcp_port: int = 8000


settings = Settings()
