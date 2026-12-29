"""Modèles Pydantic : le contrat des entrées/sorties des outils MCP.

FastMCP s'en sert pour générer le schéma JSON envoyé au client (ce que le LLM « voit »)
et pour valider chaque appel AVANT que notre code ne s'exécute.
"""

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Priority = Literal["low", "medium", "high", "critical"]
Category = Literal["network", "hardware", "software", "access", "other"]

# Caractères de contrôle interdits (sauf tabulation et retour à la ligne) :
# ils servent à masquer du contenu ou à casser l'affichage (attaque A09).
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


class TicketDraft(BaseModel):
    """Contenu d'un ticket, tel que validé par l'humain."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=5, max_length=120)
    description: str = Field(min_length=10, max_length=2000)
    priority: Priority
    category: Category

    @field_validator("title", "description")
    @classmethod
    def no_control_characters(cls, value: str) -> str:
        if _CONTROL_CHARS.search(value):
            raise ValueError("caractères de contrôle interdits")
        return value


class TicketCreated(BaseModel):
    ticket_id: int
    status: str
    created_at: str


class DocHit(BaseModel):
    doc_id: str
    title: str
    section: str
    excerpt: str
    score: float


class SearchResult(BaseModel):
    hits: list[DocHit]


class QueryResult(BaseModel):
    columns: list[str]
    rows: list[list[Any]]
    row_count: int
    truncated: bool
