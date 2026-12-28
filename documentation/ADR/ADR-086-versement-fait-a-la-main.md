# Titre:
Versement à un partenaire fait à la main

# Status:
Accepté (Godwin, 28 décembre 2026).

# Contexte :
Semoa encaisse, mais ne verse pas encore : il faut Semoa Pro (ADR-084). Les versements aux hôtes, chauffeurs et propriétaires restent « Planifié ». L'équipe peut les payer elle-même, mais rien ne permet de l'enregistrer : changer le statut dans l'admin Django n'écrit pas la sortie au grand livre, ne retient pas ce qu'un hôte doit encore, et contourne la double validation.

# Options
Option 1 : Attendre Semoa Pro. Les partenaires ne sont pas payés, ou le sont hors de la comptabilité.

Option 2 : Un bouton qui change le statut. C'est rapide, mais il permet de payer deux fois.

Option 3 : Enregistrer le versement avec les mêmes contrôles que l'envoi automatique.

# Décision
Nous retenons l'option 3.

- **Deux temps.** L'écran donne d'abord le montant exact, le compte Mobile Money et ce qui bloque. L'équipe paie, puis saisit la référence.
- **Jamais deux fois.** Un versement qui part tout seul ne se paie pas à la main : il faut qu'aucun prestataire de versement ne soit actif, ou que le versement soit en échec. S'il a déjà été créé chez un prestataire, il y est relu, et refusé s'il est parti ou illisible.
- **Mêmes règles que le worker** : date prévue atteinte, compte de l'hôte actif, changement de numéro en attente (ADR-056), double validation au-delà du seuil (GL-10), retenue des sommes à récupérer (GL-23).
- **Le montant payé est renvoyé** à l'enregistrement. S'il a changé entre-temps, l'enregistrement est refusé.
- **Grand livre** : la sortie s'écrit sur le compte d'argent choisi, par défaut celui qui a encaissé. Un paiement fait depuis la banque ne vide donc pas le compte Semoa.
- **Chaque produit garde ses règles** : il donne son versement, le compte et ce qui le bloque par le registre (`ProduitPaye.payable`).
- Le numéro complet n'est montré qu'avec la permission « Opérations financières », et chaque consultation va au journal d'activité.

# Conséquences :
positives (bénéfices)
- Les partenaires peuvent être payés sans attendre Semoa Pro, avec une comptabilité juste.
- L'hôte reçoit le même email que pour un versement automatique.

négatifs (inconvénients)
- L'argent part hors de l'application : rien ne prouve que la référence saisie est bonne. Le rapprochement le dira.
- Les versements des transferts et des locations ne sont pas encore au grand livre : ils sont suivis, sans écriture.

Impacts futurs
- Avec Semoa Pro, les versements repartiront seuls. La saisie ne servira plus que pour ceux en échec.
