# Titre:
Jeton Google ou Apple lié à la connexion qui l'a demandé

# Status:
Accepté (29 décembre 2026), dans le lot de corrections de sécurité demandé par Godwin.

# Contexte :
Sur le site, Google et Apple donnent au navigateur un jeton d'identité, que l'API vérifie puis échange contre une session. Ce jeton reste valable jusqu'à son expiration (une heure chez Google). Quelqu'un qui l'intercepte peut l'envoyer lui-même à l'API et entrer dans le compte.

Google et Apple savent recopier dans leur jeton une valeur choisie par le site, le `nonce`. Rien ne l'utilisait.

L'application mobile appelle les mêmes routes. Son module Google peut ajouter sur iPhone un `nonce` à lui, que l'application ne connaît pas : l'API ne doit donc pas refuser tout `nonce` inattendu.

# Options
Option 1 : un `nonce` créé et gardé par l'API. Une route et un stockage de plus, pour chaque clic sur le bouton.

Option 2 : une valeur tirée par le navigateur, dont seule l'empreinte part chez Google ou Apple. L'API reçoit la valeur avec le jeton et compare. Rien à stocker.

# Décision
Nous retenons l'option 2.

- Le navigateur tire une valeur secrète à chaque clic, et donne à Google ou Apple `kwaba.` suivi de son empreinte SHA-256.
- Le jeton contient l'empreinte, jamais la valeur : le jeton seul ne suffit plus.
- L'API exige la valeur quand le `nonce` du jeton commence par `kwaba.`. Les autres jetons (application mobile) passent comme avant.
- La règle est dans `apps/users/domain/sign_in_nonce.py`, commune à Google et Apple.

# Conséquences :
positives (bénéfices)
- Un jeton du site volé est inutilisable sans la valeur, que Google et Apple ne reçoivent jamais.
- Aucun changement pour l'application mobile, et aucun ordre de déploiement à respecter.

négatifs (inconvénients)
- Un jeton de l'application mobile reste réutilisable jusqu'à son expiration.

Impacts futurs
- L'application pourra envoyer le même `nonce` dès que ses deux modules le permettront, sans changer l'API.
