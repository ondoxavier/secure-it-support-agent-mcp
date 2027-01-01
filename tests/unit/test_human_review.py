"""Service de validation humaine : décision -> valeur de reprise du graphe (+ jeton signé)."""

import time

import pytest
from pydantic import SecretStr, ValidationError

from src.agent.human_review import ProposalExpired, build_resume, pending_ticket
from src.config import settings
from src.mcp_server.approval import verify_token
from src.mcp_server.models import TicketDraft

SECRET = SecretStr("k" * 64)
TICKET = {"title": "Écran noir", "description": "L'écran reste noir depuis ce matin.",
          "priority": "medium", "category": "hardware"}


@pytest.fixture(autouse=True)
def strong_secret(monkeypatch):
    monkeypatch.setattr(settings, "approval_secret", SECRET)


@pytest.fixture
def pending():
    return {"type": "ticket_approval", "ticket": dict(TICKET), "proposed_at": time.time()}


def test_approve_issues_a_token_bound_to_the_proposed_ticket(pending):
    resume = build_resume(pending, "approve", "alice")
    assert resume["action"] == "approve" and resume["ticket"] == TICKET
    claims = verify_token(resume["approval_token"], TicketDraft(**TICKET), SECRET)
    assert claims.approved_by == "alice"


def test_edit_issues_a_token_bound_to_the_edited_ticket(pending):
    resume = build_resume(pending, "edit", "bob", edits={"priority": "high"})
    assert resume["ticket"]["priority"] == "high"
    verify_token(resume["approval_token"], TicketDraft(**{**TICKET, "priority": "high"}), SECRET)


def test_reject_issues_no_token(pending):
    resume = build_resume(pending, "reject", "alice", reason="doublon")
    assert resume == {"action": "reject", "reviewer": "alice", "reason": "doublon"}


def test_invalid_edit_is_refused(pending):
    with pytest.raises(ValidationError):
        build_resume(pending, "edit", "bob", edits={"priority": "super-urgent"})


def test_reviewer_is_mandatory(pending):
    with pytest.raises(ValueError, match="validateur"):
        build_resume(pending, "approve", "  ")


def test_unknown_action_is_refused(pending):
    with pytest.raises(ValueError, match="inconnue"):
        build_resume(pending, "force", "alice")


def test_expired_proposal_cannot_be_approved(pending):
    late = pending["proposed_at"] + settings.approval_token_ttl_seconds + 1
    with pytest.raises(ProposalExpired):
        build_resume(pending, "approve", "alice", now=late)


def test_pending_ticket_ignores_other_interrupts():
    class Interrupt:
        def __init__(self, value):
            self.value = value

    assert pending_ticket({}) is None
    assert pending_ticket({"__interrupt__": [Interrupt({"type": "autre"})]}) is None
    assert pending_ticket({"__interrupt__": [Interrupt({"type": "ticket_approval", "ticket": {}})]})
