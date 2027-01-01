"""Outils partagés par les tests."""

import psycopg
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.config import PROJECT_ROOT, settings


class ScriptedLLM(BaseChatModel):
    """Faux LLM qui renvoie une suite de réponses écrites à l'avance.

    Permet de tester la MÉCANIQUE du graphe (pause, reprise, écriture en base) de façon
    déterministe, gratuite et sans réseau. Le comportement du vrai LLM est testé à part
    (tests/evaluations).
    """

    responses: list[AIMessage]
    calls: int = 0

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        message = self.responses[min(self.calls, len(self.responses) - 1)].model_copy()
        self.calls += 1
        return ChatResult(generations=[ChatGeneration(message=message)])


def tool_call(name: str, args: dict, call_id: str = "call_1") -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id, "type": "tool_call"}])


class _AdminSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")
    postgres_user: str
    postgres_password: SecretStr


def admin_connect() -> psycopg.Connection:
    """Connexion administrateur RÉSERVÉE AUX TESTS, pour vérifier ce qui a réellement été écrit.

    Le code applicatif n'a, lui, aucun moyen de se connecter en administrateur.
    """
    admin = _AdminSettings()
    return psycopg.connect(
        host=settings.postgres_host, port=settings.postgres_port, dbname=settings.postgres_db,
        user=admin.postgres_user, password=admin.postgres_password.get_secret_value(), connect_timeout=3,
    )
