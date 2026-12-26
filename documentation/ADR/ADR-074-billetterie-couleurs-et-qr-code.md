# Titre:
Kwa-Ba Billetterie : couleurs de l'événement et QR code personnalisé

# Status:
Accepté (Fadel, 27 décembre 2026). La lecture sur de vrais téléphones et sur papier reste à essayer.

# Contexte :
Un mariage a ses couleurs. L'équipe doit pouvoir les choisir à l'œil, sans taper de code, et les retrouver sur la salle, la carte, la tenue des invités et le QR code. Mais un QR code trop pâle ou trop dessiné ne se lit plus, et l'invité reste à la porte.

# Options
Option 1 : Couleurs libres pour chaque élément. Souple, mais vite chargé et parfois illisible.

Option 2 : Quatre couleurs au maximum par événement. Chaque élément pointe vers l'une d'elles, plus claire ou plus foncée. Le QR code est contrôlé.

# Décision
Nous retenons l'option 2.

- **Une seule fiche par événement** (`EventModel.style`, JSON) : couleurs, parties de la salle, QR code, tenue. Une partie garde le rang de sa couleur : changer la couleur change tout.
- **Le serveur vérifie tout** (`domain/style.py`) : une à quatre couleurs, blanc en plus, codes `#RRGGBB`.
- **QR code lisible, sans exception** : dessin foncé sur fond clair, contraste d'au moins 4,5 pour 1, sinon refus. Le navigateur le relit aussi avec `jsQR` : net, petit, sombre et de biais.
- **Quatre formes** : rond, doux, carré, classique. Correction d'erreurs au niveau H ; quatre caractères au plus au centre ; la forme classique n'a rien au centre.
- **La forme ne change pas les droits** : le contenu du code et le contrôle à l'entrée restent ceux de l'ADR-073. On peut changer les couleurs sans refaire les billets.
- **Photo d'un tissu** : les couleurs sont calculées dans le navigateur, la photo n'est jamais envoyée.
- **Dessin du QR code** : `qrcode-generator` (MIT, sans dépendance) donne les cases, nous dessinons les formes.

# Conséquences :
positives (bénéfices)
- Une palette choisie une fois, appliquée partout.
- Une fiche couleurs à donner au décorateur et à l'imprimeur.

négatifs (inconvénients)
- La salle dessinée est une salle type, pas la vraie.
- La relecture dans le navigateur ne remplace pas un essai sur papier.

Impacts futurs
- Logo d'un organisateur au centre du code ; aperçu de la vraie salle quand son plan sera relevé.
