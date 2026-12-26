# Titre:
Kwa-Ba Billetterie : pages publiques des événements, dans un style « verre »

# Status:
Accepté (style validé par Fadel, 26 décembre 2026).

# Contexte :
Les événements publics ont besoin de pages visibles par tous et trouvables sur Google. Fadel souhaite un style propre à ces pages : fond sombre et flou, cartes en verre dépoli, grosses lettres pour les catégories. Le reste du site garde son style clair.

# Options
Option 1 : Ajouter ce style au thème commun (Tailwind). Il serait utilisable partout, mais il risquerait de s'étendre au reste du site.

Option 2 : Le garder dans la fonctionnalité, avec un module CSS et sa police.

# Décision
Nous retenons l'option 2, dans `client/src/features/billetterie/`.

- **Pages** `/evenements` et `/evenements/<id>`, en français et en anglais, rendues par le serveur et relues toutes les minutes. Masquées avec `MODULE_BILLETTERIE`.
- **Police** Gajraj One (licence OFL, gardée dans le dépôt), pour les titres seulement. Les prix et les textes restent en Inter.
- **Accessibilité** : les lecteurs d'écran lisent le texte d'origine, pas « PReMIUM ». Boutons de 46 px, contour visible au clavier, cartes unies si le navigateur ne gère pas le flou.
- **Heures** affichées à l'heure de Lomé, où que soit le visiteur.
- **Événements privés** : ils garderont des cartes claires et sobres, à part.

# Conséquences :
positives (bénéfices)
- Le style peut changer sans toucher au reste du site.

négatifs (inconvénients)
- Le flou peut ralentir un téléphone ancien : à essayer sur un vrai appareil.

Impacts futurs
- La vente n'est pas ouverte : la page montre le total et annonce l'ouverture. La commande et le paiement feront l'objet d'un ADR.
- L'affiche de l'événement reste à ajouter.
