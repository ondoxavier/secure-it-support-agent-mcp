"""Jetons d'approbation humaine pour create_ticket.

Format : <payload en base64url>.<signature HMAC-SHA256 en base64url>
Le payload contient :
  - fp    : empreinte SHA-256 du contenu exact du ticket validé ;
  - exp   : date d'expiration (timestamp Unix) ;
  - nonce : identifiant unique (usage unique garanti par la contrainte UNIQUE en base) ;
  - by    : identité du validateur.

Le jeton est émis par l'API (phase 5) quand un humain approuve, et vérifié ici par le
serveur MCP. Le LLM ne connaît pas la clé secrète : il ne peut ni fabriquer un jeton, ni
réutiliser un jeton pour un autre contenu (l'empreinte ne correspondrait plus).

Le module « échoue fermé » : clé absente ou trop faible => aucune création possible.
"""

import base64
import hashlib
import hmac
import json
import time
import uuid
from dataclasses import dataclass

from pydantic import SecretStr

from src.mcp_server.models import TicketDraft

MIN_SECRET_LENGTH = 32
MAX_TOKEN_LENGTH = 1000


class ApprovalError(Exception):
    """Jeton absent, invalide, expiré ou ne correspondant pas au ticket."""


@dataclass(frozen=True)
class ApprovalClaims:
    nonce: str
    approved_by: str


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _key(secret: SecretStr | None) -> bytes:
    value = secret.get_secret_value() if secret else ""
    if len(value) < MIN_SECRET_LENGTH:
        raise ApprovalError(
            "Configuration invalide : APPROVAL_SECRET absent ou trop court "
            f"(min {MIN_SECRET_LENGTH} caractères). Création de ticket désactivée."
        )
    return value.encode()


def _sign(payload_b64: str, key: bytes) -> str:
    return _b64encode(hmac.new(key, payload_b64.encode("ascii"), hashlib.sha256).digest())


def ticket_fingerprint(ticket: TicketDraft) -> str:
    """Empreinte canonique du ticket : le moindre changement de contenu la modifie."""
    canonical = json.dumps(ticket.model_dump(), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def issue_token(
    ticket: TicketDraft,
    approved_by: str,
    secret: SecretStr | None,
    ttl_seconds: int,
    now: float | None = None,
) -> str:
    """Émet un jeton pour CE ticket. Appelé uniquement après une décision humaine."""
    key = _key(secret)
    now = time.time() if now is None else now
    payload = {
        "fp": ticket_fingerprint(ticket),
        "exp": int(now + ttl_seconds),
        "nonce": uuid.uuid4().hex,
        "by": approved_by,
    }
    payload_b64 = _b64encode(json.dumps(payload, separators=(",", ":")).encode())
    return f"{payload_b64}.{_sign(payload_b64, key)}"


def verify_token(
    token: str,
    ticket: TicketDraft,
    secret: SecretStr | None,
    now: float | None = None,
) -> ApprovalClaims:
    """Vérifie le jeton pour ce ticket ; lève ApprovalError sinon."""
    key = _key(secret)
    if not token or len(token) > MAX_TOKEN_LENGTH or token.count(".") != 1:
        raise ApprovalError("Jeton d'approbation absent ou mal formé.")

    payload_b64, signature = token.split(".")
    # compare_digest : comparaison en temps constant (pas de fuite par mesure du temps)
    if not hmac.compare_digest(signature, _sign(payload_b64, key)):
        raise ApprovalError("Signature du jeton d'approbation invalide.")

    try:
        payload = json.loads(_b64decode(payload_b64))
        fingerprint, expires_at = str(payload["fp"]), int(payload["exp"])
        nonce, approved_by = str(payload["nonce"]), str(payload["by"])
    except (ValueError, KeyError, TypeError):
        raise ApprovalError("Contenu du jeton d'approbation illisible.") from None

    if (time.time() if now is None else now) > expires_at:
        raise ApprovalError("Jeton d'approbation expiré.")
    if not hmac.compare_digest(fingerprint, ticket_fingerprint(ticket)):
        raise ApprovalError("Le ticket ne correspond pas au contenu approuvé par l'humain.")
    return ApprovalClaims(nonce=nonce, approved_by=approved_by)
