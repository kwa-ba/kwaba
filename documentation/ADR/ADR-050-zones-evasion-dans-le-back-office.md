# Titre:
Kwa-Ba Évasion : zones ouvertes pilotées depuis le back-office par les super administrateurs, et retrait d'une formule de la collection par l'équipe

# Status:
Accepté (30 novembre 2026). Remplace, dans l'ADR-049, le réglage des zones par `EVASION_ZONES`.

# Contexte :
L'ADR-049 ouvre les zones du littoral par une variable d'environnement, `EVASION_ZONES`. Ouvrir une zone demande alors une PR dans `kwa-ba-infra`, Ansible (mots de passe sudo et Vault) et un redéploiement. Or l'ouverture d'une zone suit le terrain (des établissements vérifiés à Agbodrafo, par exemple) : c'est une décision de l'équipe, qui doit pouvoir se prendre sans accès au serveur.

Par ailleurs, l'équipe ne voit pas les formules saisies par les hôtes : elle ne peut ni savoir ce qu'un établissement promet (la Garantie Kwa-Ba en dépend), ni écarter une formule trompeuse.

L'interrupteur du module, `MODULE_EVASION`, reste dans l'environnement : c'est le verrou des fondateurs, volontairement lourd à lever.

# Options
Option 1 : Garder `EVASION_ZONES` dans l'environnement et laisser les formules sans écran d'équipe. Rien à construire, mais lent, réservé à qui a les accès au serveur, et sans contrôle des formules.

Option 2 : Une table des zones dans le module `evasion`, basculée depuis le back-office, et une section « Kwa-Ba Évasion » du back-office pour suivre et retirer les formules.

# Décision
Nous retenons l'option 2 (décision de Godwin du 29 novembre 2026, maquette du 30 novembre).

- **Zones** : `EvasionZoneModel`, une ligne par zone du littoral (code, ouverte, qui et quand). La migration crée les cinq zones **ouvertes** : c'est le comportement de la préprod jusqu'ici, et sans effet en production tant que le module est masqué. `EVASION_ZONES` disparaît du code, des exemples d'environnement et de `kwa-ba-infra` : une seule source.
- **Règle** : une zone est ouverte aux voyageurs si le module est affiché **et** si sa ligne est ouverte.
- **Bascule d'une zone** : réservée aux **super administrateurs**, après confirmation, tracée dans le journal d'activité. Possible module masqué, pour préparer l'ouverture.
- **Retrait d'une formule** : l'équipe ne modifie jamais une formule (Modèle A : l'établissement en est responsable), mais peut la **retirer de la collection**, avec un motif obligatoire. Le retrait est un état de la formule (qui, quand, motif), pas une suppression : l'annonce reste publiée, ce que l'hôte a saisi reste intact, la formule sort de la recherche et de la fiche. L'hôte voit qu'elle a été retirée et pourquoi, et ne peut pas l'y remettre lui-même ; l'équipe peut l'y **remettre**. Retrait et remise sont tracés dans le journal d'activité.
- **Back-office** : section `evasion` des droits des administrateurs, API sous `/api/v1/admin/evasion/` ; lecture pour les administrateurs de la section ; zones, liste filtrable des formules (zone, formule, recherche, zone fermée), fiche de détail.

# Conséquences :
positives (bénéfices)
- Ouvrir ou fermer une zone se fait en un clic, sans accès au serveur, et reste tracé.
- L'équipe voit ce que promettent les établissements et peut écarter une formule sans effacer le travail de l'hôte.

négatifs (inconvénients)
- La liste des zones ouvertes n'est plus dans `kwa-ba-infra` : elle se lit dans le back-office et le journal d'activité.
- Une requête de plus pour connaître les zones ouvertes (une petite table).

Impacts futurs
- Le barème des transferts par zone (R1, R7) pourra lire les zones ouvertes par `evasion.api.open_zones()`.
- La vérification par l'agent des promesses d'une formule (lot légal) se greffera sur la fiche du back-office.
