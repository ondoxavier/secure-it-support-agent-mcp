-- =====================================================================
-- 03_seed.sql : 50 incidents fictifs
--
-- Les dates sont RELATIVES à now() (« il y a N jours ») pour que les
-- scénarios « cette semaine » / « ce mois-ci » aient toujours des données,
-- quel que soit le jour où la base est créée.
-- Les incidents sont classés du plus ancien (id 1) au plus récent (id 50).
-- =====================================================================

WITH seed (title, description, category, severity, status, service, assignee, days_ago, hours_to_resolve) AS (
    VALUES
    ('Imprimante du 2e étage hors ligne', 'L''imprimante du 2e étage n''apparaît plus sur le réseau.', 'hardware', 'low', 'closed', 'Impression', 'Support proximité', 90, 6),
    ('Compte verrouillé après plusieurs tentatives', 'L''utilisateur a saisi un mauvais mot de passe cinq fois de suite.', 'access', 'medium', 'closed', 'Active Directory', 'Équipe Identités', 87, 1),
    ('VPN inaccessible depuis le site de Lyon', 'Aucun collaborateur du site de Lyon ne parvient à se connecter au VPN.', 'network', 'high', 'closed', 'VPN', 'Équipe Réseau', 85, 5),
    ('Messagerie : impossible d''envoyer des e-mails', 'Les e-mails sortants restent bloqués dans la boîte d''envoi.', 'software', 'high', 'closed', 'Messagerie', 'Équipe Collaboration', 82, 3),
    ('Écran externe non détecté', 'Le second écran n''est pas détecté via la station d''accueil.', 'hardware', 'low', 'closed', 'Poste de travail', 'Support proximité', 80, 24),
    ('ERP : lenteurs à la validation des factures', 'La validation d''une facture prend plus de deux minutes.', 'software', 'medium', 'closed', 'ERP', 'Équipe Applications', 78, 30),
    ('Wi-Fi invité instable en salle de réunion', 'Le Wi-Fi invité se déconnecte régulièrement en salle Everest.', 'network', 'low', 'closed', 'Wi-Fi', 'Équipe Réseau', 75, 48),
    ('Accès refusé au dossier partagé RH', 'Une gestionnaire RH n''a plus accès au partage RH après sa mutation.', 'access', 'medium', 'closed', 'Partages réseau', 'Équipe Identités', 72, 4),
    ('Switch du datacenter en panne', 'Panne d''un switch cœur de réseau : plusieurs serveurs injoignables.', 'network', 'critical', 'closed', 'Datacenter', 'Équipe Réseau', 70, 3),
    ('Teams : pas de son en visioconférence', 'Aucun son en réunion Teams alors que le casque fonctionne ailleurs.', 'software', 'low', 'closed', 'Visioconférence', 'Équipe Collaboration', 67, 8),
    ('Ordinateur portable ne démarre plus', 'Le portable reste sur écran noir à l''allumage.', 'hardware', 'medium', 'closed', 'Poste de travail', 'Support proximité', 65, 52),
    ('VPN : déconnexions toutes les 10 minutes', 'La connexion VPN tombe toutes les dix minutes environ.', 'network', 'medium', 'closed', 'VPN', 'Équipe Réseau', 62, 20),
    ('Certificat expiré sur l''intranet', 'Le navigateur affiche une alerte de sécurité sur l''intranet.', 'software', 'high', 'closed', 'Intranet', 'Équipe Applications', 60, 2),
    ('MFA : code de validation non reçu', 'Le SMS de double authentification n''arrive pas.', 'access', 'medium', 'closed', 'Active Directory', 'Équipe Identités', 57, 2),
    ('Perte de connexion internet sur le site de Nantes', 'Le site de Nantes n''a plus d''accès internet.', 'network', 'critical', 'closed', 'Internet', 'Équipe Réseau', 55, 4),
    ('Synchronisation OneDrive en échec', 'OneDrive affiche une erreur de synchronisation permanente.', 'software', 'low', 'closed', 'Stockage', 'Équipe Collaboration', 52, 26),
    ('Clavier défectueux', 'Plusieurs touches du clavier ne répondent plus.', 'hardware', 'low', 'closed', 'Poste de travail', 'Support proximité', 50, 72),
    ('ERP : erreur 500 au module comptabilité', 'Le module comptabilité renvoie une erreur 500 à l''ouverture.', 'software', 'high', 'closed', 'ERP', 'Équipe Applications', 47, 6),
    ('Demande d''accès à l''application de paie bloquée', 'La demande d''accès est bloquée dans le circuit de validation.', 'access', 'medium', 'closed', 'Paie', 'Équipe Identités', 45, 10),
    ('VPN : authentification refusée pour les nouveaux arrivants', 'Les comptes créés cette semaine ne peuvent pas se connecter au VPN.', 'network', 'medium', 'closed', 'VPN', 'Équipe Réseau', 42, 7),
    ('Imprimante couleur : bourrage papier récurrent', 'Bourrage papier à chaque impression recto verso.', 'hardware', 'low', 'closed', 'Impression', 'Support proximité', 40, 30),
    ('Base de données ERP saturée', 'L''espace disque de la base ERP est plein : l''ERP est bloqué.', 'software', 'critical', 'closed', 'ERP', 'Équipe Applications', 37, 5),
    ('Wi-Fi : réseau d''entreprise introuvable au 3e étage', 'Le réseau Wi-Fi d''entreprise n''apparaît plus au 3e étage.', 'network', 'medium', 'closed', 'Wi-Fi', 'Équipe Réseau', 35, 9),
    ('Messagerie : boîte aux lettres pleine', 'La boîte aux lettres a atteint son quota.', 'software', 'low', 'resolved', 'Messagerie', 'Équipe Collaboration', 33, 1),
    ('Accès VPN impossible depuis un hôtel', 'Le Wi-Fi de l''hôtel semble bloquer le VPN.', 'network', 'low', 'resolved', 'VPN', 'Équipe Réseau', 30, 3),
    ('Lenteurs générales du poste de travail', 'Le poste met plus de cinq minutes à démarrer.', 'hardware', 'low', 'resolved', 'Poste de travail', 'Support proximité', 28, 20),
    ('ERP : export des rapports en échec', 'L''export Excel des rapports mensuels échoue.', 'software', 'medium', 'resolved', 'ERP', 'Équipe Applications', 26, 14),
    ('Mot de passe expiré, impossible de le changer', 'Le changement de mot de passe échoue avec une erreur de complexité.', 'access', 'medium', 'resolved', 'Active Directory', 'Équipe Identités', 24, 2),
    ('Coupure réseau dans l''open space B', 'Plus aucune prise réseau ne fonctionne dans l''open space B.', 'network', 'high', 'resolved', 'Réseau local', 'Équipe Réseau', 22, 3),
    ('Visioconférence : caméra non reconnue', 'La caméra de la salle Kilimandjaro n''est pas reconnue.', 'hardware', 'low', 'resolved', 'Visioconférence', 'Support proximité', 20, 5),
    ('Intranet inaccessible', 'L''intranet renvoie une erreur 503 pour tous les utilisateurs.', 'software', 'high', 'resolved', 'Intranet', 'Équipe Applications', 18, 2),
    ('Partage réseau Finance en lecture seule', 'Le service Finance ne peut plus modifier les fichiers du partage.', 'access', 'medium', 'resolved', 'Partages réseau', 'Équipe Identités', 16, 6),
    ('VPN : lenteurs importantes en fin de journée', 'Le débit VPN chute fortement après 17 h.', 'network', 'medium', 'resolved', 'VPN', 'Équipe Réseau', 14, 28),
    ('Station d''accueil non fonctionnelle', 'La station d''accueil ne charge plus le portable.', 'hardware', 'low', 'resolved', 'Poste de travail', 'Support proximité', 12, 22),
    ('Messagerie : réception des e-mails retardée', 'Les e-mails arrivent avec plus d''une heure de retard.', 'software', 'medium', 'resolved', 'Messagerie', 'Équipe Collaboration', 11, 5),
    ('Pare-feu : blocage d''un site partenaire', 'Le portail d''un partenaire est bloqué par le pare-feu.', 'network', 'medium', 'resolved', 'Pare-feu', 'Équipe Réseau', 10, 4),
    ('ERP : impossible de créer un bon de commande', 'La création d''un bon de commande échoue à l''enregistrement.', 'software', 'high', 'in_progress', 'ERP', 'Équipe Applications', 9, NULL),
    ('Disque du serveur de fichiers presque plein', 'Le serveur de fichiers est occupé à 95 %.', 'hardware', 'high', 'in_progress', 'Stockage', 'Équipe Infrastructure', 8, NULL),
    ('Compte de service expiré pour l''application de paie', 'Les traitements de nuit de la paie échouent.', 'access', 'high', 'resolved', 'Paie', 'Équipe Identités', 7, 3),
    ('Switch d''étage défaillant au bâtiment C', 'Le switch du 2e étage du bâtiment C redémarre en boucle.', 'network', 'critical', 'in_progress', 'Réseau local', 'Équipe Réseau', 6, NULL),
    ('ERP : erreur de connexion pour le service compta', 'Le service comptabilité ne peut plus se connecter à l''ERP.', 'software', 'high', 'open', 'ERP', 'Équipe Applications', 5, NULL),
    ('VPN : échec de connexion après la mise à jour du client', 'Depuis la mise à jour du client VPN, la connexion échoue.', 'network', 'high', 'in_progress', 'VPN', 'Équipe Réseau', 4.5, NULL),
    ('Imprimante du 1er étage : file d''attente bloquée', 'Les impressions restent bloquées dans la file d''attente.', 'hardware', 'low', 'open', 'Impression', 'Support proximité', 4, NULL),
    ('Ransomware suspecté sur un poste de la comptabilité', 'Des fichiers chiffrés avec une extension inconnue ont été détectés.', 'software', 'critical', 'open', 'Sécurité', 'Équipe Sécurité', 3.5, NULL),
    ('MFA : application d''authentification désynchronisée', 'Les codes générés par l''application sont refusés.', 'access', 'medium', 'open', 'Active Directory', 'Équipe Identités', 3, NULL),
    ('Wi-Fi saturé lors des réunions plénières', 'Le Wi-Fi est inutilisable dans l''auditorium au-delà de 100 personnes.', 'network', 'medium', 'in_progress', 'Wi-Fi', 'Équipe Réseau', 2.5, NULL),
    ('ERP : calcul de TVA incorrect sur les factures', 'Le taux de TVA appliqué est erroné sur les factures émises.', 'software', 'critical', 'open', 'ERP', 'Équipe Applications', 2, NULL),
    ('Écran qui scintille', 'L''écran scintille en permanence.', 'hardware', 'low', 'open', 'Poste de travail', 'Support proximité', 1.5, NULL),
    ('Accès refusé au CRM pour un commercial', 'Un commercial ne peut plus se connecter au CRM.', 'access', 'medium', 'open', 'CRM', 'Équipe Identités', 1, NULL),
    ('VPN : certificat client expiré', 'Le certificat VPN de plusieurs portables a expiré.', 'network', 'high', 'open', 'VPN', NULL, 0.5, NULL)
)
INSERT INTO incidents (title, description, category, severity, status, service, assignee, created_at, resolved_at)
SELECT
    title,
    description,
    category::incident_category,
    severity::severity_level,
    status::incident_status,
    service,
    assignee,
    now() - days_ago::float8 * interval '1 day',
    now() - days_ago::float8 * interval '1 day' + hours_to_resolve * interval '1 hour'
FROM seed
ORDER BY days_ago DESC;
