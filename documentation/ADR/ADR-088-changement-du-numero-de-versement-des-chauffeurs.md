# Titre:
Changement du numéro de versement des chauffeurs : mêmes règles que les hôtes et les loueurs

# Status:
Accepté (Godwin, 29 décembre 2026).

# Contexte :
L'ADR-056 protège le numéro Mobile Money des hôtes et des loueurs : confirmation, email et 48 heures d'attente. Les chauffeurs y sont cités dans les impacts futurs. Leur numéro change encore tout de suite, sans confirmation ni trace.

# Options
Option 1 : Réserver le changement à l'équipe. C'est simple, mais chaque chauffeur doit appeler.

Option 2 : Inscrire les chauffeurs dans le mécanisme de l'ADR-056.

# Décision
Nous retenons l'option 2, sans règle nouvelle.

- Le changement est gardé sous le compte Kwa-Ba du chauffeur (`compte_id`). Un chauffeur sans compte est géré par l'équipe, dont les modifications s'appliquent tout de suite.
- **Tous ses versements attendent** pendant le délai : transferts et locations avec chauffeur, envoyés par le worker ou payés à la main (ADR-086).
- `transferts` tient la fiche du chauffeur : il inscrit la fonction qui applique le changement, et dit à `locations` si un versement doit attendre.
- La part d'un propriétaire sur un transfert fait avec son véhicule attend aussi pendant le changement de son numéro : l'ADR-056 ne couvrait que ses locations.

# Conséquences :
positives (bénéfices)
- Les trois bénéficiaires (hôte, loueur, chauffeur) suivent la même règle.

négatifs (inconvénients)
- Un chauffeur qui change de numéro attend 48 heures son prochain versement.

Impacts futurs
- Les écrans actuels ne proposent pas de modifier ce numéro après l'inscription. Un futur écran devra demander la confirmation, comme celui de l'hôte.
