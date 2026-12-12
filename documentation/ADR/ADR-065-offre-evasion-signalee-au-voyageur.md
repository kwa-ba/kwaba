# Titre:
Signaler l'offre Kwa-Ba Évasion au voyageur dès la carte et en haut de l'annonce

# Status:
Accepté (12 décembre 2026).

# Contexte :
Une annonce qui a une offre Évasion vérifiée ne le montre qu'à deux endroits :
- **sur la carte de résultat** : un badge avec le nom de la collection (« Bord de mer »), qui ne dit pas qu'il s'agit de Kwa-Ba Évasion. En thème sombre, il est en plus illisible (texte clair sur fond blanc fixe) ;
- **sur la page de l'annonce** : le bloc de l'offre, sous la galerie. Un voyageur qui ne descend pas ne voit jamais qu'il s'agit d'une offre Évasion.

Le voyageur ne sait pas non plus ce qu'est Kwa-Ba Évasion.

# Options
Option 1 : Laisser tel quel et ne corriger que le contraste du badge.

Option 2 : Nommer la marque sur la carte et en haut de l'annonce, avec une aide courte qui explique l'offre.

# Décision
Nous retenons l'option 2.

- **Carte de résultat** : un seul badge par offre, « Kwa-Ba Évasion · <collection> », aux couleurs du thème (comme le badge du type). Pas d'aide sur la carte : toute la carte est un lien, et un bouton à l'intérieur d'un lien serait mal lu par les lecteurs d'écran et ouvrirait l'annonce au toucher.
- **Haut de l'annonce** : sous le titre, le même badge, qui mène au bloc de l'offre, suivi d'un bouton ⓘ. L'aide s'ouvre au survol et au focus sur ordinateur, au toucher sur mobile, et se ferme avec Échap, un second toucher ou un toucher ailleurs.
- **Texte de l'aide** : ce qu'est l'offre, et ce qui a été vérifié. La promesse « vérifiée sur place » est exacte : un voyageur ne voit que les offres vérifiées par un agent (`is_visible_to_traveller`).
- **Bloc de l'offre** : il garde sa place.

Le code reste dans `features/evasion` (`OfferCardBadges`, `OfferHeaderBadges`, `EvasionInfo`) ; la page de l'annonce les assemble.

# Conséquences :
positives (bénéfices)
- Le voyageur reconnaît une offre Évasion avant d'ouvrir l'annonce, et sait ce qu'elle garantit.
- Le badge se lit dans les deux thèmes.

négatifs (inconvénients)
- Une lecture des offres de plus sur la page de l'annonce (la même clé de cache que le bloc : pas de deuxième appel).

Impacts futurs
- L'application mobile pourra reprendre le même badge et la même aide.
