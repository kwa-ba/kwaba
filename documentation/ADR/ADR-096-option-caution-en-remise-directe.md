# Titre:
Ouvrir la caution en remise directe, et fermer la caution détenue par Kwa-Ba, selon les CGV en vigueur

# Status:
Accepté (1er janvier 2027). Ouverture automatique, plafond et délais validés par la direction financière.

# Contexte :
ADR-095 a préparé le barème des prochaines CGV : l'hôte reçoit la caution en main propre, contre reçu, et la rend lui-même. Le parcours de réservation ne connaît encore que l'ancien modèle : Garantie Kwa-Ba renforcée (forfait payé à Kwa-Ba) et caution séquestrée (détenue par Kwa-Ba).

Les CGV actuelles interdisent la remise directe ; les prochaines suppriment la garantie renforcée. Les deux modèles doivent donc se relayer exactement à la date d'effet, sans déploiement ni réglage ce jour-là.

# Options
Option 1 : Un paramètre de la finance, basculé à la main le jour dit. Simple, mais un oubli met le site en contradiction avec ses CGV.

Option 2 : Une date d'ouverture écrite dans un paramètre. Automatique, mais à garder égale à celle des CGV, qui peut bouger.

Option 3 : Lire les CGV en vigueur : si elles publient le barème `{{ direct_deposit_scale }}`, le nouveau modèle s'applique.

# Décision
Nous retenons l'option 3.

- **Signal unique** : `legal.api.in_force_uses(document, variable)`. `paiements.direct_deposit_open()` s'en sert pour les CGV et le barème de la remise directe.
- **Logements** : quand le signal est vrai, l'option `direct` s'ouvre ; `enhanced_guarantee` et `escrow` se ferment, quels que soient leurs paramètres.
- **Annonces déjà en garantie renforcée** : rien n'est converti, car l'hôte n'a pas choisi de taux. Les nouvelles réservations se font sans forfait, avec la Garantie standard, et le formulaire de l'annonce invite l'hôte à choisir une autre option.
- **Réservations déjà faites** : elles gardent leur garantie ou leur caution, figées à la réservation.
- **Montant** : taux de l'hôte × prix des nuits, plafonné au prix moyen d'une nuit et à 50 000 F, arrondi aux 500 F inférieurs ; rien sous 5 000 F. Toutes ces valeurs viennent des paramètres d'ADR-095.
- **Champ séparé** : la réservation fige `direct_deposit_amount`. Il n'entre pas dans `deposit_amount`, donc ni dans le total payé, ni au grand livre, ni au registre des cautions, ni dans les remboursements.
- **Montant montré avant le paiement** : le client renvoie `expected_direct_deposit` en réservant. S'il diffère du calcul, la réservation est refusée. S'il est absent (ancienne application mobile), aucune caution n'est due.
- **Location de véhicules** : sous les nouvelles CGV, la caution n'est plus encaissée en ligne, même si le réglage `caution_en_ligne` est resté allumé ; le client la règle au propriétaire à la remise.

# Conséquences :
positives (bénéfices)
- Le site et les CGV ne peuvent pas se contredire, et personne n'a rien à faire le jour de la bascule.
- L'argent que Kwa-Ba ne touche pas ne peut pas entrer dans ses comptes par erreur.

négatifs (inconvénients)
- Si le brouillon des CGV oublie `{{ direct_deposit_scale }}`, l'option ne s'ouvre pas.
- Une réservation faite avec une application mobile qui n'affiche pas la caution n'en a pas.

Impacts futurs
- L'application mobile doit afficher la caution et envoyer `expected_direct_deposit`.
- Les litiges sur une caution remise directement se traitent hors du back-office : Kwa-Ba donne un avis et ne retient rien.
- Une fois les dernières réservations à l'ancien modèle soldées, `escrow` et `enhanced_guarantee` pourront être retirés du code.
- Complète ADR-036, ADR-067 et ADR-095.
