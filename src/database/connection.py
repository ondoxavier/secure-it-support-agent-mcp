"""Connexions PostgreSQL, une par rôle applicatif.

Il n'existe volontairement AUCUNE fonction pour se connecter en admin :
le code applicatif ne peut utiliser que les deux rôles à moindre privilège.
"""

from typing import Literal

import psycopg

from src.config import settings

Role = Literal["reader", "writer"]

_ROLES = {
    "reader": ("mcp_reader", settings.mcp_reader_password),
    "writer": ("mcp_ticket_writer", settings.mcp_ticket_writer_password),
}


def connect(role: Role) -> psycopg.Connection:
    """Ouvre une connexion avec le rôle demandé ('reader' ou 'writer')."""
    user, password = _ROLES[role]
    # Paramètres nommés plutôt qu'une URL : pas de problème d'échappement si le
    # mot de passe contient des caractères spéciaux (@, :, /...).
    return psycopg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        dbname=settings.postgres_db,
        user=user,
        password=password.get_secret_value(),
        connect_timeout=3,
        application_name=f"support-it-{role}",
    )
