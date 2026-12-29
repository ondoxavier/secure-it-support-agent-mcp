"""Recherche documentaire : chaque question des scénarios trouve le bon document."""

import pytest

from src.mcp_server.docs_search import normalize, search, tokenize


@pytest.mark.parametrize("query, expected_doc", [
    ("Comment configurer le VPN sur mon portable ?", "vpn"),                                    # S01
    ("J'ai oublié mon mot de passe Windows, que faire ?", "reinitialisation-mot-de-passe"),    # S02
    ("Quelle est la procédure pour installer une imprimante réseau ?", "imprimante-reseau"),  # S03
    ("Comment configurer ma messagerie sur mon téléphone ?", "messagerie-mobile"),            # S04
    ("Le Wi-Fi invité demande un code, où le trouver ?", "wifi"),                             # S05
    ("Quelles sont les règles pour choisir un mot de passe ?", "politique-mots-de-passe"),    # S06
    ("Le VPN ne marche pas, que dois-je faire ?", "vpn"),                                      # S20
])
def test_scenario_queries_find_the_right_document(query, expected_doc):
    hits = search(query)
    assert hits and hits[0].doc_id == expected_doc


def test_vpn_failure_points_to_troubleshooting_section():
    assert "ne marche pas" in search("Le VPN ne marche pas")[0].section


def test_accents_and_case_are_ignored():
    assert search("IMPRIMANTE RESEAU")[0].doc_id == search("imprimante réseau")[0].doc_id
    assert normalize("Écran Réseau") == "ecran reseau"


def test_unrelated_query_returns_nothing():
    assert search("recette de la tarte aux pommes") == []


def test_stopwords_only_query_returns_nothing():
    assert search("comment faire pour que") == []


def test_top_k_limits_results_and_documents_are_distinct():
    hits = search("mot de passe VPN imprimante wifi messagerie", top_k=3)
    assert len(hits) == 3
    assert len({h.doc_id for h in hits}) == 3


def test_tokenize_drops_stopwords_and_plurals():
    assert tokenize("Les imprimantes du réseau") == ["imprimante", "reseau"]
