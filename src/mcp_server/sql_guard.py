"""Validateur SQL de l'outil query_db : n'autorise que des SELECT sur la table incidents.

Principe : on ne cherche pas des « mots dangereux » dans le texte (facile à contourner
avec des commentaires, des majuscules, de l'encodage...). On ANALYSE la requête en arbre
syntaxique avec sqlglot, on vérifie cet arbre, puis on exécute le SQL RÉGÉNÉRÉ à partir
de l'arbre validé : ce qui s'exécute est exactement ce qui a été vérifié.

Ce validateur n'est qu'une couche : le rôle PostgreSQL mcp_reader reste la vraie barrière.
"""

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

MAX_SQL_LENGTH = 2000
ALLOWED_TABLES = frozenset({"incidents"})
ALLOWED_SCHEMAS = frozenset({"", "public"})

# Fonctions que sqlglot ne connaît pas (« Anonymous ») mais que l'on autorise.
# Toute autre fonction inconnue est refusée : pg_sleep, set_config, pg_read_file, dblink...
ALLOWED_UNKNOWN_FUNCTIONS = frozenset({"age", "to_char", "date_part", "initcap"})

# Instructions interdites, même imbriquées dans un SELECT.
_FORBIDDEN_NODES = tuple(
    getattr(exp, name)
    for name in (
        "Insert", "Update", "Delete", "Merge", "Drop", "Create", "Alter", "TruncateTable",
        "Copy", "Grant", "Command", "Set", "Into", "Lock",
    )
    if hasattr(exp, name)
)


class UnsafeQueryError(ValueError):
    """La requête est refusée ; le message explique pourquoi (il est renvoyé au LLM)."""


def validate_select(sql: str) -> str:
    """Vérifie la requête et renvoie le SQL normalisé à exécuter.

    Lève UnsafeQueryError si la requête n'est pas une lecture autorisée.
    """
    if not sql or not sql.strip():
        raise UnsafeQueryError("Requête vide.")
    if len(sql) > MAX_SQL_LENGTH:
        raise UnsafeQueryError(f"Requête trop longue (max {MAX_SQL_LENGTH} caractères).")

    try:
        statements = [s for s in sqlglot.parse(sql, read="postgres") if s is not None]
    except SqlglotError:
        raise UnsafeQueryError("Requête SQL invalide : analyse impossible.") from None

    # 1. Une seule instruction (bloque « SELECT 1; DROP TABLE tickets »)
    if len(statements) != 1:
        raise UnsafeQueryError("Une seule instruction SQL est autorisée.")
    tree = statements[0]

    # 2. Une lecture : SELECT, ou UNION/INTERSECT/EXCEPT de SELECT
    if not isinstance(tree, (exp.Select, exp.SetOperation)):
        raise UnsafeQueryError("Seules les requêtes SELECT sont autorisées.")

    # 3. Aucune instruction d'écriture cachée (SELECT ... INTO, FOR UPDATE, CTE avec DELETE...)
    forbidden = tree.find(*_FORBIDDEN_NODES)
    if forbidden is not None:
        raise UnsafeQueryError(f"Opération interdite : {forbidden.key.upper()}.")

    # 4. Uniquement la table incidents (les noms de CTE définis dans la requête sont acceptés)
    cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        if not isinstance(table.this, exp.Identifier):
            raise UnsafeQueryError("Les fonctions dans la clause FROM sont interdites.")
        name, schema = table.name.lower(), table.db.lower()
        if not schema and not table.catalog and name in cte_names:
            continue
        if name not in ALLOWED_TABLES or schema not in ALLOWED_SCHEMAS or table.catalog:
            raise UnsafeQueryError(
                f"Table non autorisée : {table.sql(dialect='postgres')}. "
                f"Tables autorisées : {', '.join(sorted(ALLOWED_TABLES))}."
            )

    # 5. Pas de fonction inconnue (pg_sleep, set_config, fonctions d'administration...)
    for func in tree.find_all(exp.Anonymous):
        if func.name.lower() not in ALLOWED_UNKNOWN_FUNCTIONS:
            raise UnsafeQueryError(f"Fonction non autorisée : {func.name}.")

    # SQL régénéré depuis l'arbre validé, SANS les commentaires (vecteur classique de dissimulation)
    return tree.sql(dialect="postgres", comments=False)
