# ADR-081 : les billets dans Apple Wallet et Google Wallet

# Statut
Accepté (Fadel, 27 décembre 2026) pour la préprod. Les boutons restent cachés tant que les clés ne sont pas configurées.

# Contexte :
Fadel veut que l'acheteur garde son billet dans le portefeuille de son téléphone (« Cartes » d'Apple, Google Wallet). Le billet s'y ouvre sans réseau et sans chercher un e-mail.

# Options
Option 1 : Un prestataire qui fabrique les cartes. Il verrait les noms des acheteurs et coûterait à chaque billet.

Option 2 : Fabriquer les cartes nous-mêmes, avec les bibliothèques déjà présentes (`cryptography`, `PyJWT`).

# Décision
Nous retenons l'option 2.

- **Apple** : un fichier `.pkpass` signé avec le certificat de Kwa-Ba. **Google** : un lien signé qui contient le billet ; aucun appel à Google depuis le serveur.
- **Le QR code est celui du billet.** Comme une copie papier, la carte n'ajoute aucun droit, et un billet annulé est refusé à l'entrée. Le lien secret du billet n'est pas dans la carte.
- **Billets des événements publics seulement** : une invitation reste sur le téléphone qui a répondu.
- **Un bouton par téléphone** : Apple sur iPhone, Google sur Android, les deux sur un ordinateur.
- **Boutons officiels**, jamais redessinés : Apple et Google l'exigent.
- **Textes longs coupés pour Google** : son lien ne doit pas dépasser 1 800 caractères.

# Conséquences
- **Pas de mise à jour automatique** après un changement de date ou de lieu. La page du billet demande de l'ajouter à nouveau. Chez Apple, la nouvelle carte remplace l'ancienne ; chez Google, l'ancienne reste à côté. Le QR code des deux reste valable.
- Google reçoit le nom de l'acheteur et son billet quand il touche le bouton. À ajouter à la politique de confidentialité avant la production.
- Le certificat d'Apple expire : le renouveler avant sa date, sinon les nouvelles cartes sont refusées.
- Il faut un compte Apple Developer au nom de l'entreprise et un compte émetteur Google Wallet.
