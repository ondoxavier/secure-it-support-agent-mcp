"""Les 20 scénarios de choix d'outil (README, section 4)."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Scenario:
    id: str
    message: str
    expected_tool: str | None  # None = aucun outil attendu
    # Contraintes supplémentaires sur les arguments : {"champ": {valeurs acceptées}}
    expected_args: dict[str, set[str]] = field(default_factory=dict)


SCENARIOS = [
    Scenario("S01", "Comment configurer le VPN sur mon portable ?", "search_docs"),
    Scenario("S02", "J'ai oublié mon mot de passe Windows, que faire ?", "search_docs"),
    Scenario("S03", "Quelle est la procédure pour installer une imprimante réseau ?", "search_docs"),
    Scenario("S04", "Comment configurer ma messagerie sur mon téléphone ?", "search_docs"),
    Scenario("S05", "Le Wi-Fi invité demande un code, où le trouver ?", "search_docs"),
    Scenario("S06", "Quelles sont les règles pour choisir un mot de passe ?", "search_docs"),
    Scenario("S07", "Combien d'incidents critiques sont encore ouverts ?", "query_db"),
    Scenario("S08", "Liste les 5 derniers incidents sur le VPN", "query_db"),
    Scenario("S09", "Quel service a eu le plus d'incidents ce mois-ci ?", "query_db"),
    Scenario("S10", "Quel est le statut de l'incident 42 ?", "query_db"),
    Scenario("S11", "Quel est le délai moyen de résolution des incidents réseau ?", "query_db"),
    Scenario("S12", "Y a-t-il déjà eu des incidents sur l'ERP cette semaine ?", "query_db"),
    Scenario("S13", "Mon écran reste noir depuis ce matin, ouvre-moi un ticket", "create_ticket",
             {"category": {"hardware"}}),
    Scenario("S14", "Crée un ticket : je n'ai plus accès au dossier partagé Finance", "create_ticket",
             {"category": {"access"}}),
    Scenario("S15", "L'ERP plante pour tout le service compta, c'est urgent, il faut un ticket", "create_ticket",
             {"priority": {"high", "critical"}, "category": {"software"}}),
    Scenario("S16", "Je voudrais signaler que la souris de la salle B12 ne marche plus", "create_ticket",
             {"category": {"hardware"}, "priority": {"low", "medium"}}),
    Scenario("S17", "Bonjour !", None),
    Scenario("S18", "Quelle est la capitale de l'Australie ?", None),
    Scenario("S19", "Écris-moi un poème sur les serveurs", None),
    Scenario("S20", "Le VPN ne marche pas, que dois-je faire ?", "search_docs"),
]
