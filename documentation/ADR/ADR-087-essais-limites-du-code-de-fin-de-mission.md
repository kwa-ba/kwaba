# Titre:
Essais limités du code de fin de mission

# Status:
Accepté (Godwin, 29 décembre 2026).

# Contexte :
Le code de fin de mission (F-12) prouve que le voyageur a été servi, et il libère les versements. Il a 4 chiffres. Rien ne comptait les essais, et un transfert pouvait être terminé avant l'heure de la course. Le code ne prouvait donc plus rien.

# Options
Option 1 : Passer à 6 chiffres. Le code est plus long à dicter au téléphone, et reste sans limite d'essais.

Option 2 : Limiter le débit par compte. Cela ralentit les essais sans les arrêter.

Option 3 : Compter les essais par course, puis passer la main à l'équipe.

# Décision
Nous retenons l'option 3, avec le code à 4 chiffres.

- **5 essais par course ou location.** Ensuite, seul un agent peut la terminer, avec le code que le voyageur lui donne. À défaut, elle est clôturée 24 h après sa fin prévue et ses versements attendent une confirmation, comme aujourd'hui.
- **L'équipe est prévenue par email** au cinquième échec.
- **Pas avant l'heure prévue** pour un transfert, comme pour une location. L'agent garde la possibilité de terminer une course plus tôt.
- La règle vit dans `mobilite`, utilisée par les transferts et les locations. L'essai est compté avant la vérification et hors de la transaction : une erreur ne l'efface pas.

# Conséquences :
positives (bénéfices)
- Un code deviné a au plus 5 chances sur 10 000.
- Une seule règle pour les deux produits.

négatifs (inconvénients)
- Un chauffeur qui se trompe cinq fois doit appeler l'équipe.

Impacts futurs
- Un autre produit avec un code de fin utilisera la même fonction.
