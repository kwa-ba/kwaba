# ADR-082 : les quotas par groupe d'invités

# Statut
Accepté (Fadel, 27 décembre 2026) pour la préprod.

# Contexte :
Pour un événement privé, plusieurs familles ou cercles d'amis se partagent les places. Sans limite pour chacun, le premier qui donne sa liste prend les places des autres. Le cahier des charges prévoit des quotas par groupe d'invités, facultatifs.

# Options
Option 1 : Un simple nom de groupe sur chaque foyer, avec un total affiché. Rien n'empêche le dépassement.

Option 2 : Des groupes avec un nombre de places, que le serveur ne laisse jamais dépasser.

Option 3 : Un lien par famille pour remplir elle-même sa liste. C'est du libre-service, prévu plus tard.

# Décision
Nous retenons l'option 2.

- **Facultatif** : sans groupe, seule la capacité compte, comme avant.
- **Un foyer utilise ses places une seule fois**, même invité à plusieurs moments. La capacité de chaque moment reste vérifiée à part (R1).
- **Les places rendues reviennent au groupe** : un foyer qui ne vient pas, ou vient moins nombreux, libère les siennes. S'il change d'avis après qu'elles ont été redonnées, sa carte dit que les places sont prises, sans citer le groupe.
- **Un nouveau foyer a toujours un groupe** dès qu'il en existe un, sinon il échapperait aux quotas. Les foyers plus anciens sont rangés d'un coup, ou un par un.
- **Un quota ne descend pas sous les places déjà données.** Supprimer un groupe garde ses invités, sans groupe.
- **Promettre plus de places que la salle** est signalé, pas refusé : deux groupes peuvent être invités à des moments différents, et la capacité protège toujours l'entrée.
- **Import** : chaque famille envoie sa liste, l'équipe choisit son groupe. Une colonne « Groupe » (ou « Côté ») passe avant ce choix. Une liste trop longue est signalée avant l'enregistrement, et rien n'est ajouté.
- **L'hôte** voit les places de chaque groupe sur sa page, sans pouvoir les changer.

# Conséquences
- Chaque ajout ou réponse verrouille l'événement : deux ajouts simultanés ne se partagent pas les dernières places.
- Les noms des groupes sont effacés avec la liste, 30 jours après l'événement.
- Une exception à l'entrée prend toujours dans la réserve, jamais dans un quota.
