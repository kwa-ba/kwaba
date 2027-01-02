# Titre:
Modifier les mentions légales, les CGU et la politique de confidentialité depuis le back-office

# Status:
Accepté (2 janvier 2027). Complète ADR-067 et revient sur un point : les mentions légales ne restent plus dans le code.

# Contexte :
Depuis ADR-067, les CGV se modifient au back-office. Les mentions légales, les CGU et la politique de confidentialité sont toujours écrites en React, en français et en anglais : changer d'hébergeur, de prestataire de paiement ou de directeur de la publication demande un développeur et un déploiement.

ADR-067 laissait les mentions légales dans le code parce que personne ne les accepte et que les numéros de la société y sont déjà dynamiques. Mais le reste du texte (dirigeants, hébergeur, prestataire de paiement) change aussi.

Trois différences avec les CGV :
- les mentions légales ne sont pas un contrat : ni préavis, ni email ;
- le préavis de 30 jours vient d'un article différent selon le document (CGV art. 23.1, CGU art. 14.2, politique de confidentialité) ;
- la case « J'accepte les CGU » est cochée à l'inscription, mais le serveur n'en garde aucune trace.

# Options
Option 1 : Des champs séparés au back-office (hébergeur, directeur de la publication…). Simple à remplir, mais une phrase nouvelle demande toujours un développeur, et rien n'est historisé.

Option 2 : Étendre le module `legal` à ces trois documents, avec des règles propres à chacun.

# Décision
Nous retenons l'option 2.

**Règles par document** (`legal/documents.py`) : titre, page publique, et article qui impose le préavis. Un document sans cet article (les mentions légales) s'applique dès sa publication, sans email. L'écran du back-office affiche ces règles et ne propose pas de choix inutile.

**Données de la société** : elles restent des variables (RCCM, NIF, capital, adresse, téléphone…), jamais recopiées dans un texte. Un élément de liste qui utilise un numéro facultatif encore vide (IPDCP, commerce électronique, téléphone) est masqué, comme aujourd'hui.

**Crédits** (photos, polices, icônes) : un bloc `{{ site_credits }}` fourni par le code, parce qu'ils dépendent des fichiers du site. L'éditeur continue donc de refuser les liens vers d'autres sites.

**Reprise** : chaque texte actuel devient la version 1 par migration, à l'identique et sans email, puis son code React est retiré.

**Preuve de l'acceptation des CGU** : le compte garde la version en vigueur à sa création. Les comptes déjà créés gardent ce champ vide : on n'invente pas de preuve.

**Restent dans le code** : la politique de cookies, qui décrit ce que le code dépose réellement, et la page « Annulation et remboursement », qui résume les CGV.

**Livraison** : une PR pour les règles et les mentions légales, une pour les CGU, une pour la politique de confidentialité.

# Conséquences :
positives (bénéfices)
- Ces textes se modifient sans développeur, avec le même écran et le même historique que les CGV.
- L'acceptation des CGU est prouvée pour les nouveaux comptes.
- Ajouter un document légal ne touche plus aux règles de publication.

négatifs (inconvénients)
- Si l'API ne répond pas, ces pages affichent un message et le contact au lieu du texte, comme `/cgv`.
- L'hébergeur et le prestataire de paiement sont écrits dans deux textes (mentions légales et confidentialité) : un changement se publie aux deux endroits.
- Les liens de contact n'ont plus d'objet propre à chaque paragraphe : l'email porte le titre du document.

Impacts futurs
- Relier la page « Annulation et remboursement » aux CGV, pour ne plus recopier leurs barèmes.
