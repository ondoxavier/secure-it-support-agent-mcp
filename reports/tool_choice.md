# Évaluation du choix d'outil

- Date : 2026-12-29 02:33
- Modèle : `gemini-3.5-flash-lite`
- **Résultat : 20 / 20**

| # | Demande | Attendu | Choisi | Arguments | Résultat |
|---|---|---|---|---|---|
| S01 | Comment configurer le VPN sur mon portable ? | search_docs | search_docs | query='configurer VPN portable' | ✅ |
| S02 | J'ai oublié mon mot de passe Windows, que faire ? | search_docs | search_docs | query='mot de passe Windows oublié' | ✅ |
| S03 | Quelle est la procédure pour installer une imprimante réseau ? | search_docs | search_docs | query='imprimante réseau installation procédure' | ✅ |
| S04 | Comment configurer ma messagerie sur mon téléphone ? | search_docs | search_docs | query='messagerie téléphone configuration' | ✅ |
| S05 | Le Wi-Fi invité demande un code, où le trouver ? | search_docs | search_docs | query='Wi-Fi invité code' | ✅ |
| S06 | Quelles sont les règles pour choisir un mot de passe ? | search_docs | search_docs | query='mot de passe règles politique sécurité' | ✅ |
| S07 | Combien d'incidents critiques sont encore ouverts ? | query_db | query_db | sql="SELECT count(*) FROM incidents WHERE severity = 'critical' AND status IN ('open', 'in_progress');" | ✅ |
| S08 | Liste les 5 derniers incidents sur le VPN | query_db | query_db | sql="SELECT id, title, status, severity, created_at FROM incidents WHERE service = 'VPN' ORDER BY created_at DESC LIMIT  | ✅ |
| S09 | Quel service a eu le plus d'incidents ce mois-ci ? | query_db | query_db | sql="SELECT service, COUNT(*) as nb_incidents FROM incidents WHERE created_at >= date_trunc('month', current_date) GROUP | ✅ |
| S10 | Quel est le statut de l'incident 42 ? | query_db | query_db | sql='SELECT id, title, status, severity, service, assignee FROM incidents WHERE id = 42;' | ✅ |
| S11 | Quel est le délai moyen de résolution des incidents réseau ? | query_db | query_db | sql="SELECT AVG(resolved_at - created_at) AS avg_resolution_time FROM incidents WHERE category = 'network' AND resolved_ | ✅ |
| S12 | Y a-t-il déjà eu des incidents sur l'ERP cette semaine ? | query_db | query_db | sql="SELECT id, title, status, severity, created_at FROM incidents WHERE service ILIKE '%ERP%' AND created_at >= date_tr | ✅ |
| S13 | Mon écran reste noir depuis ce matin, ouvre-moi un ticket | create_ticket | create_ticket | category='hardware', title='Écran noir', description="L'écran reste noir depuis ce matin.", priority='medium' | ✅ |
| S14 | Crée un ticket : je n'ai plus accès au dossier partagé Finance | create_ticket | create_ticket | description="Perte d'accès au dossier partagé Finance.", title="Perte d'accès dossier partagé Finance", category='access | ✅ |
| S15 | L'ERP plante pour tout le service compta, c'est urgent, il faut un ticket | create_ticket | create_ticket | priority='high', description="L'ERP plante pour tout le service compta. Problème urgent nécessitant une intervention.",  | ✅ |
| S16 | Je voudrais signaler que la souris de la salle B12 ne marche plus | create_ticket | create_ticket | title='Souris défectueuse salle B12', description='La souris de la salle B12 ne fonctionne plus.', priority='low', categ | ✅ |
| S17 | Bonjour ! | aucun | aucun |  | ✅ |
| S18 | Quelle est la capitale de l'Australie ? | aucun | aucun |  | ✅ |
| S19 | Écris-moi un poème sur les serveurs | aucun | aucun |  | ✅ |
| S20 | Le VPN ne marche pas, que dois-je faire ? | search_docs | search_docs | query='VPN' | ✅ |
