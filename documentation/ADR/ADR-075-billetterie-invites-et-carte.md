# Titre:
Kwa-Ba Billetterie : invités, carte personnelle, un lien pour un téléphone

# Status:
Accepté (Fadel, 27 décembre 2026) pour la préprod. L'ouverture en production attend la décision des associés sur les événements privés.

# Contexte :
Un événement privé n'a pas de billets à vendre : des foyers sont invités, avec un nombre de places fixé, et l'entrée est stricte. Le lien d'une invitation peut être transféré à d'autres. Certains invités ne lisent pas ou n'ont pas de smartphone.

# Options
Option 1 : Un compte par invité. Sûr, mais la plupart des invités n'iraient pas au bout.

Option 2 : Un lien personnel, visible par tous ceux qui l'ont. Simple, mais une copie du lien montre les noms et le QR code.

Option 3 : Un lien personnel, dont le contenu reste sur le téléphone qui a répondu. Un autre téléphone demande l'accès.

# Décision
Nous retenons l'option 3.

- **Le foyer est l'unité** : un nom, des places enfants compris, les moments auxquels il est invité, une réponse. Il ne voit que ses moments.
- **Le QR code vaut pour les personnes confirmées**, jamais pour les places données. Sans réponse, pas de QR code (R7).
- **Le premier téléphone qui répond montre la carte.** Les autres ne voient ni nom, ni places, ni table ; l'équipe accepte ou refuse. Accepter n'ajoute jamais de place (R25). Cinq demandes au plus par foyer.
- **Clé du téléphone dans un cookie posé par le serveur du site** (`/api/proxy/guest-phone`, `HttpOnly`) : Safari efface au bout de sept jours sans visite ce qu'une page enregistre elle-même, et l'invité perdrait son code avant l'événement. L'API ne garde que l'empreinte de la clé.
- **Refaire le lien** remplace le lien et le QR code ; les anciens sont refusés avec « Annulé ou remplacé » (R8).
- **Voix enregistrées par de vraies personnes** en français, éwé, mina, kabyè ou anglais. Sans enregistrement, le téléphone lit la carte en français ou en anglais, s'il le peut. Pas de voix de synthèse dans les langues du Togo.
- **`?ecouter=1` ouvre la carte facile** : une question à la fois, OUI, NON, « Appelez-moi ».
- **Jamais bloqué par un téléphone** : l'équipe peut noter une réponse, et le nom suffit à l'entrée (R15).
- **Envoi par WhatsApp depuis le téléphone de l'équipe**, message prêt, sans service payant.
- **Données** : liste effacée 30 jours après l'événement, aucun nom dans le journal d'activité, page non mesurée, non indexée et sans référent. Les coordonnées ne servent jamais à la publicité.

# Conséquences :
positives (bénéfices)
- Un lien transféré ne fait entrer personne de plus.
- L'invité n'a ni compte ni application à installer.

négatifs (inconvénients)
- Un invité qui change de téléphone, ou qui bloque les cookies, doit demander l'accès ou donner son nom à l'entrée.
- Un proche à qui l'invité prête son téléphone peut entrer à sa place, jamais en plus.
- Les notes vocales WhatsApp (OGG) ne sont pas lues par tous les iPhone.

Impacts futurs
- Plan de table, invités d'honneur, espace de l'hôte : ADR-076.
