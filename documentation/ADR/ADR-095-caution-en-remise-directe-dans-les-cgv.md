# Titre:
Publier un barème de caution en remise directe pour les prochaines CGV, sans toucher à celui des CGV en vigueur

# Status:
Accepté (1er janvier 2027). Le plafond et les délais sont validés par la direction financière ; le juriste doit encore relire les articles sur la caution avant la publication.

# Contexte :
Les prochaines CGV changent le modèle de la caution des logements : le client la remet directement à l'hôte, qui la restitue. Kwa-Ba ne la détient plus, et la Garantie Kwa-Ba renforcée (article 13.7) disparaît.

L'annexe 3 est un tableau calculé (`{{ deposit_scale }}`), lu en direct dans le référentiel de la finance. Il décrit l'ancien modèle. Or ce tableau n'est pas figé avec la version publiée (ADR-067) : le modifier changerait aussitôt l'annexe des CGV en vigueur, qui le resteront pendant les 30 jours de préavis. Elles contrediraient alors leurs propres articles 13.5 à 13.7.

Le modèle du contrat hôte (articles 3.4 et 5) prévoit déjà une caution remise contre reçu, avec d'autres limites que les CGV : une nuit et 50 000 F au plus, restitution au départ ou sous 48 heures, 72 heures pour la réponse du client.

# Options
Option 1 : Modifier `deposit_scale` et ses paramètres. Simple, mais l'annexe des CGV en vigueur devient fausse pendant le préavis.

Option 2 : Écrire le nouveau tableau en dur dans le texte. Il serait figé, mais ses valeurs ne suivraient plus les réglages.

Option 3 : Ajouter une variable et des paramètres propres à la remise directe, et laisser l'ancien tableau aux anciennes versions.

# Décision
Nous retenons l'option 3.

- **Nouvelle variable** `{{ direct_deposit_scale }}`, à mettre dans le brouillon à la place de `{{ deposit_scale }}`. L'ancienne variable reste, car les versions publiées la citent.
- **Valeurs communes aux deux modèles**, sans changement : taux conseillé (10 %), taux maximal (40 %), minimum (5 000 F), arrondi (500 F), déclaration d'un dommage (48 h), contestation (7 jours).
- **Nouveaux paramètres**, alignés sur le contrat hôte : `direct_deposit_ceiling_nights` (1 nuit), `direct_deposit_ceiling_fcfa` (50 000 F), `direct_deposit_return_hours` (48 h), `direct_deposit_reply_hours` (72 h). À 0, le plafond en nuits ne s'applique pas et sa ligne disparaît du tableau.
- **`caution_restitution_heures`** est libellé « ancien modèle » et garde sa valeur : le worker le lit encore pour toute caution détenue par Kwa-Ba.
- **Location sans chauffeur** : `contestation_retenue_heures` passe de 72 h à 168 h (7 jours), plus favorable au client que les CGV en vigueur.
- **Heure supplémentaire du chauffeur** : paramètre `chauffeur_heure_sup` (1 000 F), lu par le site et par la variable `{{ driver.extra_hour }}`.
- **Aperçu** : l'éditeur des CGV affiche les vrais tableaux et plus seulement leur nom, pour les contrôler avant de publier.

# Conséquences :
positives (bénéfices)
- Les CGV en vigueur ne changent pas avant la date d'effet des nouvelles.
- Le plafond et les délais se règlent sans développeur, jusqu'à la publication et après.

négatifs (inconvénients)
- Deux tableaux coexistent tant que d'anciennes versions des CGV sont consultables.
- Le tableau reste calculé en direct : changer un de ces paramètres après la publication change l'annexe affichée.

Impacts futurs
- La caution en remise directe n'existe pas encore dans le parcours de réservation d'un logement : elle devra être prête à la date d'effet, et la Garantie renforcée fermée (`garantie_renforcee_active`).
- Complète ADR-036, ADR-048 et ADR-067.
