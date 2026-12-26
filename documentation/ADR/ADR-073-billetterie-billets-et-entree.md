# Titre:
Kwa-Ba Billetterie : billets avec QR code et contrôle à l'entrée depuis un téléphone

# Status:
Accepté (Fadel, 26 décembre 2026). Le scan sans réseau reste à faire.

# Contexte :
Chaque billet doit faire entrer le bon nombre de personnes, une seule fois, même si plusieurs téléphones le lisent en même temps. Les personnes de l'accueil n'ont pas de compte Kwa-Ba et ne doivent rien installer. Les invitations privées utiliseront le même contrôle.

# Options
Option 1 : Un QR code qui contient les données du billet, signées. Lisible sans réseau, mais il ne dit pas si le billet a déjà servi.

Option 2 : Un QR code qui contient un code au hasard, vérifié par le serveur.

# Décision
Nous retenons l'option 2.

- **Règle d'or** : un code ou un lien n'ajoute jamais de droit. Il désigne un droit d'entrée (`PassModel`) dont les places sont comptées par le serveur.
- **Billets** créés une seule fois, dans la transaction qui confirme le paiement ; tout de suite si la commande est gratuite. Le code du QR et le lien du billet sont différents : lire l'un ne donne pas l'autre.
- **QR code** : une adresse `/e/<code>`. Un appareil photo ordinaire ouvre une page neutre, la même pour tous (R24).
- **Lectures simultanées** : le billet est verrouillé pendant la lecture. Dix lectures au même instant ne font entrer qu'une fois (testé sur PostgreSQL).
- **Réseau faible** : chaque demande porte un identifiant ; la renvoyer ne compte pas deux entrées.
- **Billet pour plusieurs personnes** : l'accueil indique combien entrent, en plusieurs fois si besoin.
- **Téléphones** autorisés un par un, par le back-office ou par le code du responsable, et retirés à tout moment. Dix essais du code pour tout l'événement, puis un quart d'heure d'attente.
- **Entrée par le nom** toujours possible (R15). **Exception** : code du responsable, prise sur la réserve, inscrite au journal (R9, R30).
- **Lecture par la caméra** : `BarcodeDetector` quand le navigateur l'a, sinon `jsQR` (Apache 2.0, sans dépendance), chargé à la demande.
- **Caméra** autorisée par `Permissions-Policy` sur `/entree/` seulement ; elle reste interdite partout ailleurs.

# Conséquences :
positives (bénéfices)
- Rien à installer, Android comme iPhone.
- Les invitations privées n'auront qu'à créer des droits d'entrée.

négatifs (inconvénients)
- Sans réseau, l'entrée s'arrête : il faut une liste papier en attendant le mode hors ligne.

Impacts futurs
- Mode hors ligne avec un téléphone principal ; QR code rotatif pour les billets chers.
- À essayer sur de vrais téléphones, Android ancien et iPhone, et sur papier.
