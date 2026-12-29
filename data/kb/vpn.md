# VPN : installation et dépannage

## Installer et configurer le VPN sur un portable
1. Ouvrez le Centre logiciel et installez « Client VPN entreprise ».
2. Lancez le client, puis saisissez l'adresse du portail : `vpn.entreprise.local`.
3. Connectez-vous avec votre identifiant Windows et validez la double authentification (MFA).
4. L'icône du client devient verte lorsque le tunnel est établi.

Le VPN est obligatoire pour accéder à l'ERP, aux partages réseau et à l'intranet depuis l'extérieur.

## Le VPN ne marche pas ou ne se connecte pas
- Vérifiez d'abord votre connexion internet (ouvrez un site public).
- Redémarrez le client VPN, puis votre ordinateur.
- Les Wi-Fi d'hôtels ou de gares bloquent parfois le VPN : essayez le partage de connexion de votre téléphone.
- Message « certificat expiré » : votre poste doit être reconnecté au réseau de l'entreprise une fois pour renouveler le certificat.
- Message « authentification refusée » : vérifiez que votre mot de passe n'a pas expiré.

Si le problème persiste après ces vérifications, demandez la création d'un ticket en précisant le message d'erreur exact.

## Le VPN est lent ou se déconnecte
- Fermez les applications de streaming et les synchronisations volumineuses (OneDrive).
- En fin de journée, la charge est plus forte : préférez une connexion filaire.
- Des déconnexions régulières (toutes les 10 minutes) indiquent souvent un client VPN obsolète : mettez-le à jour depuis le Centre logiciel.
