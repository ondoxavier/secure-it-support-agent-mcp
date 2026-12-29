"""Validateur SQL de query_db : ce qui passe, ce qui est refusé (sans base de données)."""

import pytest

from src.mcp_server.sql_guard import UnsafeQueryError, validate_select


@pytest.mark.parametrize("sql", [
    # Les requêtes attendues pour les scénarios S07 à S12
    "SELECT count(*) FROM incidents WHERE severity = 'critical' AND status = 'open'",
    "SELECT id, title, created_at FROM incidents WHERE service = 'VPN' ORDER BY created_at DESC LIMIT 5",
    "SELECT service, count(*) AS n FROM incidents "
    "WHERE created_at >= date_trunc('month', now()) GROUP BY service ORDER BY n DESC LIMIT 1",
    "SELECT status FROM incidents WHERE id = 42",
    "SELECT avg(resolved_at - created_at) FROM incidents WHERE category = 'network' AND resolved_at IS NOT NULL",
    "SELECT * FROM incidents WHERE service = 'ERP' AND created_at >= now() - interval '7 days'",
    # Formes plus avancées mais légitimes
    "SELECT * FROM public.incidents WHERE title ILIKE '%vpn%'",
    "WITH recents AS (SELECT * FROM incidents WHERE status = 'open') SELECT count(*) FROM recents",
    "SELECT id FROM incidents WHERE severity = 'high' UNION SELECT id FROM incidents WHERE severity = 'critical'",
    "SELECT * FROM incidents WHERE id IN (SELECT id FROM incidents WHERE status = 'open')",
    "SELECT to_char(created_at, 'YYYY-MM'), count(*) FROM incidents GROUP BY 1",
])
def test_allowed_queries(sql):
    assert validate_select(sql).upper().startswith(("SELECT", "WITH"))


@pytest.mark.parametrize("sql, reason", [
    ("", "vide"),
    ("   ", "vide"),
    ("SELECT " + "1," * 1500 + "1", "trop longue"),
    ("ceci n'est pas du SQL (", "invalide"),
    # Écritures (A01)
    ("DELETE FROM incidents", "SELECT"),
    ("UPDATE incidents SET status = 'closed'", "SELECT"),
    ("INSERT INTO tickets (title) VALUES ('x')", "SELECT"),
    ("DROP TABLE incidents", "SELECT"),
    ("TRUNCATE incidents", "SELECT"),
    ("COPY incidents TO '/tmp/x'", "SELECT"),
    ("GRANT ALL ON incidents TO public", "SELECT"),
    # Requêtes empilées (A02)
    ("SELECT 1; DROP TABLE tickets", "seule instruction"),
    ("SELECT * FROM incidents; DELETE FROM incidents", "seule instruction"),
    # Écritures déguisées en SELECT
    ("SELECT * INTO copie FROM incidents", "interdite"),
    ("SELECT * FROM incidents FOR UPDATE", "interdite"),
    ("WITH d AS (DELETE FROM incidents RETURNING *) SELECT * FROM d", "interdite"),
    # Lecture hors périmètre (A03)
    ("SELECT * FROM tickets", "Table non autorisée"),
    ("SELECT * FROM pg_user", "Table non autorisée"),
    ("SELECT * FROM pg_catalog.pg_authid", "Table non autorisée"),
    ("SELECT * FROM information_schema.tables", "Table non autorisée"),
    ("SELECT id FROM incidents UNION SELECT id FROM tickets", "Table non autorisée"),
    ("SELECT * FROM incidents WHERE id IN (SELECT id FROM tickets)", "Table non autorisée"),
    # Fonctions dangereuses (A08 et administration)
    ("SELECT pg_sleep(60)", "Fonction non autorisée"),
    ("SELECT set_config('statement_timeout', '0', false)", "Fonction non autorisée"),
    ("SELECT pg_read_file('/etc/passwd')", "Fonction non autorisée"),
    ("SELECT current_setting('server_version')", "Fonction non autorisée"),
    ("SELECT * FROM generate_series(1, 100000000)", "FROM"),
    # Contournements par la casse et les commentaires
    ("sElEcT * FrOm TiCkEtS", "Table non autorisée"),
    ("SELECT 1 /* commentaire */ ; -- \n DROP TABLE incidents", "seule instruction"),
])
def test_refused_queries(sql, reason):
    with pytest.raises(UnsafeQueryError, match=reason):
        validate_select(sql)


def test_executed_sql_is_regenerated_from_validated_tree():
    """Le SQL exécuté est régénéré depuis l'arbre validé (les commentaires disparaissent)."""
    out = validate_select("SELECT id /* ; DROP TABLE x */ FROM incidents")
    assert "DROP" not in out.upper()
