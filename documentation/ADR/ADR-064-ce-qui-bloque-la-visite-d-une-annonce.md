# Titre:
Dire ce qui bloque la visite d'une annonce, à l'hôte et à l'équipe, et laisser signer le contrat à qui peut créer une annonce

# Status:
Accepté (11 décembre 2026).

# Contexte :
Une annonce « en attente » n'entre dans la file de visite des agents (`annonces_a_visiter`) que si son hôte :
- a une pièce d'identité vérifiée ;
- a signé son contrat hôte, dès que Kwa-Ba est immatriculée ;
- n'a pas de candidature refusée.

En préprod, le 11 décembre 2026, une annonce créée par un compte admin est restée hors de la file sans que personne ne sache pourquoi :
- la carte de l'annonce répète « Une fois votre identité vérifiée… », même quand la pièce est vérifiée ;
- le back-office ne dit pas pourquoi une annonce en attente n'est pas visitable ;
- un admin peut créer une annonce (`peut_gerer_annonces`), mais les routes du contrat hôte sont réservées aux hôtes et candidats (`EstHote`). Il ne peut donc ni voir ni signer le contrat qu'on exige de lui avant la visite, ni réserver cette visite : c'est une impasse.

# Options
Option 1 : Dispenser les admins du contrat. Mais une annonce d'admin deviendrait visible des voyageurs sans contrat, et la règle de la file aurait une exception de plus.

Option 2 : Laisser signer le contrat à tous ceux qui peuvent créer une annonce, et calculer en un seul endroit ce qui bloque la visite, lu par la file, par l'hôte et par le back-office.

# Décision
Nous retenons l'option 2.

- **Contrat et visite** : les routes `contrats/hote/` (lecture, signature, PDF) passent à la permission `PeutGererAnnonces`, la même que la création d'annonce. Les routes de réservation de la visite (`verifications/visit/…`) suivent la même règle : un admin qui a signé doit aussi pouvoir réserver son créneau.
- **Ce qui bloque la visite** : `verifications.obstacles.visit_blockers(host_ids)` donne, par hôte, le premier obstacle dans l'ordre où l'hôte doit le lever :
  1. `candidature_refusee` ;
  2. `identite_absente`, `identite_en_controle` ou `identite_refusee` ;
  3. `contrat_non_signe` (retiré le 18 décembre 2026 : le contrat ne bloque plus la visite, seulement la mise en ligne de l'annonce validée).

  Pas d'obstacle : l'annonce est dans la file. `annonces_a_visiter` utilise cette fonction, pour que la file, l'hôte et le back-office ne se contredisent jamais.
- **Hôte** : `GET /api/v1/verifications/visit/blocker/` renvoie l'obstacle du compte connecté. La carte d'une annonce en attente affiche le message de cette étape, avec un lien quand il y a quelque chose à faire (contrat à signer, pièce à envoyer).
- **Back-office** : la liste des annonces donne `visit_blocker` pour chaque annonce en attente, affiché « Bloquée : … ».

# Conséquences :
positives (bénéfices)
- L'hôte sait ce qu'il doit faire, et l'équipe voit pourquoi une annonce n'est pas visitée.
- Un compte admin qui teste une annonce peut aller au bout du parcours.

négatifs (inconvénients)
- Une lecture de plus par page de l'espace hôte et de la liste des annonces (groupée par hôtes).

Impacts futurs
- L'application mobile affichera le même message sur la carte de l'annonce.
