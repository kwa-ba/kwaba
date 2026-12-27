# ADR-078 : changer la date ou le lieu d'un événement publié

# Statut
Accepté (Fadel, 27 décembre 2026) pour la préprod.

# Contexte :
Un événement publié ne pouvait plus être corrigé. Or une salle se libère, une date bouge, et ceux qui ont une carte ou un billet doivent le savoir (R11). Une annulation ne prévenait personne non plus.

# Options
Option 1 : Annuler et recréer l'événement. Simple à coder, mais tous les liens et QR codes déjà envoyés sont perdus.

Option 2 : Rouvrir toute la fiche à la modification. Le prix ou la capacité pourraient changer après la vente.

Option 3 : Déplacer seulement la date et le lieu, garder ce qui a été remplacé, et suivre qui est au courant.

# Décision
Nous retenons l'option 3.

- **Seuls la date et le lieu changent**, pour un moment à venir où personne n'est encore entré. Les liens, les réponses, les billets et les QR codes restent valables.
- **Chacun apprend ce qui a changé depuis ce qu'il savait** : deux déplacements donnent un seul message, un retour à la date d'origine n'en donne aucun. Changer seulement l'heure de fin ne prévient personne.
- **Invités** : la carte affiche le changement. L'équipe a la liste des foyers à prévenir, avec un message WhatsApp prêt ; un foyer qui ouvre sa carte est noté prévenu. Une nouvelle date garde ou rouvre la date limite de réponse.
- **Voix enregistrées** : celles d'avant le changement ne sont plus jouées, car elles disent l'ancienne date. L'équipe voit lesquelles refaire.
- **Acheteurs** : e-mail en français ou en anglais, envoyé par la tâche de fond. Après dix échecs ou une adresse refusée, la commande passe dans la liste des personnes à appeler.
- **Remboursement** : si le **jour** change, l'acheteur d'un billet payant a 30 jours pour rendre ses billets. Une nouvelle heure ou un nouveau lieu, le même jour, n'ouvre pas ce droit.
- **Annulation** : les mêmes personnes sont prévenues par les mêmes moyens.

# Conséquences
- Une demande de remboursement est enregistrée, pas payée : le paiement n'est pas branché.
- Aucun WhatsApp ni SMS ne part tout seul : l'équipe envoie chaque message aux invités.
- Le droit au remboursement pour un changement de lieu seul reste à confirmer avec la DAF.
