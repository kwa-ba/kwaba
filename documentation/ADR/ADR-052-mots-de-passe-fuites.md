# Titre:
Refus des mots de passe déjà apparus dans une fuite de données (Have I Been Pwned, k-anonymat)

# Status:
Accepté (6 décembre 2026).

# Contexte :
Les mots de passe sont contrôlés par les validateurs de Django : longueur, ressemblance avec le profil, liste de 20 000 mots de passe courants, mot de passe uniquement numérique. Un mot de passe comme `Marie2024!` passe tous ces contrôles, alors qu'il figure dans des fuites d'autres sites. Les robots essaient justement ces listes : c'est la première porte d'une prise de compte.

Le service Pwned Passwords de Have I Been Pwned connaît plus de 900 millions de mots de passe fuités. Il fonctionne par k-anonymat : on envoie les 5 premiers caractères de l'empreinte SHA-1, il renvoie toutes les fins d'empreinte qui commencent ainsi, et la comparaison se fait chez nous. Le service ne voit jamais le mot de passe ni son empreinte complète.

# Options
Option 1 : Ne rien ajouter. Les mots de passe fuités restent acceptés.

Option 2 : Télécharger la base complète et la garder chez nous. Plus de 30 Go à mettre à jour, pour un contrôle qui n'a lieu qu'à l'inscription et au changement.

Option 3 : Interroger le service par k-anonymat, au moment où le mot de passe est choisi, en laissant passer si le service ne répond pas.

# Décision
Nous retenons l'option 3 (décision de Godwin du 6 décembre 2026).

- **Où** : un validateur Django (`shared.securite.pwned_passwords.PwnedPasswordValidator`) dans `AUTH_PASSWORD_VALIDATORS`. Il joue partout où un mot de passe est choisi : inscription, réinitialisation, changement.
- **Quand le service est en panne** (délai de 2 s, erreur, réponse illisible) : le mot de passe est accepté et l'événement est journalisé. Personne n'est bloqué par une panne extérieure.
- **Remplissage** : l'en-tête `Add-Padding` est envoyé, pour que la taille de la réponse ne trahisse pas le préfixe demandé.
- **Message** : « Ce mot de passe est apparu dans une fuite de données, choisissez-en un autre », dans la langue de la personne.
- **Réglage** : `PWNED_PASSWORDS_URL` ; vide, le contrôle est désactivé (développement hors ligne, tests).

# Conséquences :
positives (bénéfices)
- Les mots de passe que les robots essaient en premier sont refusés dès leur choix.
- Rien de secret ne quitte le serveur.

négatifs (inconvénients)
- Un appel sortant de 2 s au plus à l'inscription et au changement de mot de passe.
- Pendant une panne du service, un mot de passe fuité peut passer.

Impacts futurs
- Les comptes existants ne sont pas contrôlés : on pourra le faire à la connexion réussie et proposer un changement.
