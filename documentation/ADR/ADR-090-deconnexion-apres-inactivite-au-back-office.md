# Titre:
Déconnexion du back-office après 30 minutes d'inactivité

# Status:
Accepté (29 décembre 2026), dans le lot de corrections de sécurité demandé par Godwin.

# Contexte :
La session du site dure 5 minutes après la fermeture du dernier onglet. Tant qu'un onglet reste ouvert, elle est prolongée chaque minute et ne se termine jamais. Au back-office, le code de double authentification (ADR-028) n'est redemandé qu'au bout de 12 heures : un ordinateur laissé sans surveillance donne accès aux comptes, aux pièces d'identité et aux finances.

# Options
Option 1 : réduire les 12 heures de l'ADR-028. Un admin au travail devrait redonner son code plusieurs fois par jour.

Option 2 : compter l'inactivité dans l'API. Les pages du back-office se rafraîchissent seules : une page oubliée paraîtrait active.

Option 3 : compter les gestes dans le navigateur (clic, clavier, défilement).

# Décision
Nous retenons l'option 3.

- **30 minutes** sans geste ferment la session, sur le site et dans l'API.
- **Un avertissement** s'affiche 2 minutes avant.
- Les onglets du même navigateur partagent le compteur.
- Seuls les admins sont concernés, au back-office et dans l'espace agent. Une visite d'agent de terrain peut durer plus longtemps.

# Conséquences :
positives (bénéfices)
- Un poste oublié se ferme seul, y compris au réveil d'un ordinateur en veille.

négatifs (inconvénients)
- Un formulaire laissé 30 minutes sans y toucher est perdu.
- La règle protège un poste oublié, pas une session volée : l'API garde ses propres limites.

Impacts futurs
- La durée est une constante du client (`IDLE_LIMIT_MS`).
