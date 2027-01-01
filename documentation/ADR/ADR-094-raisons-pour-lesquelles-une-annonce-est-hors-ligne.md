# Titre:
Dire au back-office si une annonce est en ligne et, sinon, toutes les raisons

# Status:
Accepté (1er janvier 2027).

# Contexte :
Une annonce n'est visible des voyageurs que si elle est vérifiée, non masquée, non archivée, que le compte de son hôte est actif, que le contrat hôte est signé (dès que Kwa-Ba est immatriculée) et que le site est ouvert (`HebergementQuerySet.publiees`).

À l'ouverture du site, des annonces vérifiées n'y apparaissaient pas, sans explication au back-office :
- le badge « Visible » disait seulement que l'annonce n'était pas masquée : une annonce « À vérifier » était aussi « Visible » ;
- rien ne signalait un contrat non signé ou un compte désactivé ;
- le tableau de bord comptait comme visibles des annonces absentes du site.

# Options
Option 1 : Renommer seulement « Visible » en « Non masquée ». Le badge ne trompe plus, mais l'équipe ne sait toujours pas pourquoi une annonce manque.

Option 2 : Donner la première raison, comme pour la visite (ADR-064). L'équipe lève un obstacle, puis découvre le suivant.

Option 3 : Donner toutes les raisons, calculées par le serveur.

# Décision
Nous retenons l'option 3.

- `hebergements/offline_reasons.py` donne, pour une page d'annonces, la liste des raisons de chacune : `pending_review`, `refused`, `agreement_unsigned`, `hidden`, `host_inactive`, `prelaunch`, `archived`. Liste vide : l'annonce est en ligne. Les contrats sont lus en une requête pour toute la page.
- La règle de publication ne change pas. Un test vérifie, pour chaque situation, que « aucune raison » et `publiees()` donnent la même réponse.
- La liste du back-office renvoie `offline_reasons`. L'écran affiche « En ligne », ou un badge « Hors ligne : … » par raison.
- Le filtre `online` remplace `visible` : il suit l'état réel sur le site. Le tableau de bord compte de la même façon.

# Conséquences :
positives (bénéfices)
- L'équipe voit tout de suite ce qui manque, et qui doit agir.
- Un badge « En ligne » veut dire que les voyageurs voient l'annonce.

négatifs (inconvénients)
- La règle est écrite deux fois, en SQL et en Python : une nouvelle condition de publication doit être ajoutée aux deux, sous le contrôle du test.

Impacts futurs
- L'espace hôte pourrait afficher les mêmes raisons.
