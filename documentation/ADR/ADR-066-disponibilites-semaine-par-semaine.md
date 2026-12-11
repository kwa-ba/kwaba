# Titre:
Laisser l'agent saisir ses disponibilités semaine par semaine, avec les dates

# Status:
Accepté (12 décembre 2026).

# Contexte :
L'agent publie ses disponibilités de deux façons (ADR-022) :
- une **semaine type**, qui se répète toutes les semaines ;
- des **exceptions**, date par date : « Indisponible » (la journée ou quelques heures) ou « Disponible en plus » (une plage).

Un agent aux horaires irréguliers doit donc ajouter une exception par jour, dans un formulaire en bas de page, sans jamais voir une semaine réelle avec ses dates ni les plages qui en résultent. En préprod, un agent a cherché comment dire « je suis disponible du 14 au 20 » sans le trouver.

# Options
Option 1 : Ajouter un modèle « semaine datée », lu en plus de la semaine type et des exceptions. Une troisième source de vérité, à combiner dans le calcul des créneaux.

Option 2 : Un écran par semaine datée, enregistré sous forme d'exceptions. Le modèle et le calcul des créneaux ne changent pas.

# Décision
Nous retenons l'option 2.

- **Lecture** : `GET /api/v1/agenda/availability/week/<lundi>/` donne, pour chacun des 7 jours, les plages réelles (semaine type, moins les indisponibilités, plus les ajouts), si le jour s'écarte de la semaine type, et s'il est passé.
- **Écriture** : `PUT /api/v1/agenda/availability/week/<lundi>/` `{"days": {"AAAA-MM-JJ": [{"start", "end"}]}}`. Pour chaque jour envoyé, dans une seule transaction, les exceptions de la date sont remplacées :
  - plages identiques à la semaine type : aucune exception (le jour suit de nouveau la semaine type) ;
  - aucune plage : une indisponibilité de la journée ;
  - sinon : une indisponibilité de la journée, puis un ajout par plage.
- **Règles** : une plage finit après son début ; des plages qui se chevauchent sont fusionnées ; un jour passé ou hors de la semaine est refusé ; la date donnée doit être un lundi.
- Les règles de réservation (durée, marge, préavis, horizon, limite par jour) ne changent pas. L'écran les rappelle.
- Retirer une plage n'annule jamais un rendez-vous déjà pris, comme aujourd'hui.

# Conséquences :
positives (bénéfices)
- L'agent voit et modifie une semaine réelle, datée, avec les flèches semaine précédente / suivante.
- Aucune migration ; la semaine type reste pour les agents aux horaires réguliers.

négatifs (inconvénients)
- Une semaine saisie ainsi apparaît aussi dans la liste des exceptions, en plusieurs lignes par jour.

Impacts futurs
- Une copie « reprendre la semaine précédente » pourra se faire avec les mêmes routes.
