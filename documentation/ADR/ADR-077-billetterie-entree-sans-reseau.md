# ADR-077 : entrée sans réseau, sur un seul téléphone principal

# Statut
Accepté (Fadel, 27 décembre 2026) pour la préprod.

# Contexte :
Dans une salle, le réseau peut tomber en pleine arrivée des invités. Deux téléphones coupés ne peuvent pas se prévenir : un même code passerait une fois sur chacun. Il fallait continuer sans ouvrir cette porte (R29).

# Options
Option 1 : Tous les téléphones continuent, puis on compare au retour du réseau. Rien ne s'arrête, mais la fraude n'est vue qu'après.

Option 2 : Un seul téléphone, choisi à l'avance, continue avec la liste ; les autres s'arrêtent et le disent.

Option 3 : Une application installée. Plus solide, mais il faut l'installer sur les téléphones des bénévoles.

# Décision
Nous retenons l'option 2.

- **Un seul principal par événement**, garanti par la base. Le premier téléphone autorisé pour l'accueil l'est d'office ; l'équipe (back-office) ou le responsable (son code, sur le téléphone) peut en choisir un autre.
- **Changer un principal muet** (plus de 75 secondes sans réponse) demande de confirmer qu'il ne scanne plus : il travaille peut-être seul.
- **Liste gardée sur le principal** : empreinte SHA-256 des codes, jamais les codes ; pour un invité d'honneur, seulement « appeler le protocole » (R26). Elle est renouvelée toutes les 20 secondes (60 au-delà de 400 billets), et effacée quand le téléphone n'est plus principal ou 12 heures après la fin.
- **Au retour du réseau**, chaque entrée est envoyée avec son identifiant : reçue deux fois, elle compte une fois. L'heure tient compte d'une horloge fausse.
- **Personnes entrées des deux côtés** : toutes sont comptées, puisqu'elles sont dans la salle. Le téléphone et le back-office signalent les places dépassées.
- **La page se rouvre sans réseau** sur le principal, grâce à `client/public/entree-sw.js`, limité à `/entree/`. Il ne garde aucune réponse de l'API.

# Conséquences
- Les entrées faites ailleurs dans les dernières secondes avant la coupure peuvent manquer au principal.
- Sans réseau : pas d'exception, pas d'annulation d'une entrée, pas d'arrivée enregistrée par le protocole. La liste papier reste le dernier recours.
- Les entrées non envoyées restent sur le téléphone : effacer les données du navigateur avant le retour du réseau les perd.
- Un grand événement à plusieurs portes exige un réseau sur place.
