"""Service de validation humaine : transforme la décision d'un technicien en reprise du graphe.

C'est ICI, et seulement ici, qu'un jeton d'approbation est émis : au moment où un humain
accepte (ou modifie puis accepte) un ticket. Ce module est appelé par l'interface humaine
(CLI aujourd'hui, API FastAPI en phase 7), jamais par le LLM ni par le graphe.

Répartition des responsabilités :
  - graphe LangGraph : propose le ticket et se met en PAUSE (interrupt) ;
  - ce service       : valide la décision humaine et signe le jeton (clé APPROVAL_SECRET) ;
  - serveur MCP      : vérifie le jeton avant toute écriture.
"""

import time
from typing import Literal

from src.config import settings
from src.mcp_server.approval import issue_token
from src.mcp_server.models import TicketDraft

Action = Literal["approve", "edit", "reject"]


class ProposalExpired(Exception):
    """La proposition de ticket est restée trop longtemps sans décision."""


def pending_ticket(result: dict) -> dict | None:
    """Renvoie la demande de validation en attente (ou None) à partir du résultat du graphe."""
    for item in result.get("__interrupt__", []):
        if isinstance(item.value, dict) and item.value.get("type") == "ticket_approval":
            return item.value
    return None


def build_resume(
    pending: dict,
    action: Action,
    reviewer: str,
    edits: dict | None = None,
    reason: str | None = None,
    now: float | None = None,
) -> dict:
    """Construit la valeur de reprise du graphe (Command(resume=...)) pour une décision humaine.

    Lève ValueError (décision invalide), pydantic.ValidationError (ticket modifié invalide)
    ou ProposalExpired.
    """
    reviewer = (reviewer or "").strip()
    if not reviewer:
        raise ValueError("L'identité du validateur est obligatoire (traçabilité).")
    if action not in ("approve", "edit", "reject"):
        raise ValueError(f"Action inconnue : {action!r}")

    if action == "reject":
        return {"action": "reject", "reviewer": reviewer, "reason": (reason or "").strip() or "non précisé"}

    now = time.time() if now is None else now
    if now - float(pending["proposed_at"]) > settings.approval_token_ttl_seconds:
        raise ProposalExpired("Proposition expirée : le ticket doit être reproposé.")

    fields = {**pending["ticket"], **(edits or {})} if action == "edit" else pending["ticket"]
    ticket = TicketDraft(**fields)  # la version modifiée par l'humain est validée elle aussi
    token = issue_token(ticket, reviewer, settings.approval_secret, settings.approval_token_ttl_seconds)
    return {"action": action, "reviewer": reviewer, "ticket": ticket.model_dump(), "approval_token": token}
