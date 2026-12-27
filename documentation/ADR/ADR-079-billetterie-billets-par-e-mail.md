# ADR-079 : les billets par e-mail

# Statut
Accepté (Fadel, 27 décembre 2026) pour la préprod.

# Contexte :
Après sa commande, l'acheteur n'avait que le lien de la page. S'il le perdait, il ne retrouvait plus ses billets, et l'équipe ne pouvait pas l'aider.

# Options
Option 1 : Un e-mail avec des liens seulement. Rien de périmé ne circule, mais il faut du réseau à l'entrée et rien ne s'imprime.

Option 2 : Un e-mail avec les liens et un PDF par billet, avec son QR code.

Option 3 : Un compte obligatoire pour retrouver ses billets. Un frein à l'achat.

# Décision
Nous retenons l'option 2, demandée par Fadel. Elle remplace, pour les billets, la règle « sans enregistrer d'image » du cahier des charges.

- **Un PDF par billet**, pour ne donner à chacun que le sien. Le QR code est celui de la page. Une copie ne fait entrer personne de plus, et un billet annulé est refusé, même imprimé.
- **Envoi par la tâche de fond**, dans les cinq minutes. Une panne est réessayée au passage suivant ; une adresse refusée passe à l'équipe.
- **Date ou lieu changé** : l'e-mail du changement apporte le PDF à jour.
- **Mauvaise adresse** : la commande montre `a•••@exemple.com`. L'acheteur la corrige pendant 24 heures ; ensuite, seule l'équipe le peut, pour qu'un vieux lien ne détourne pas les billets.
- **Billet perdu** : `/evenements/mes-billets` renvoie les billets à l'adresse donnée. La réponse est toujours la même : elle ne dit jamais qui a acheté.
- **Équipe** : l'onglet « Acheteurs » cherche par nom, téléphone ou référence, renvoie les billets, ou prépare un message WhatsApp avec le lien.
- **Le nom saisi n'est pas dans le texte de l'e-mail** : une commande gratuite permettrait sinon d'écrire à un inconnu au nom de Kwa-Ba.

# Conséquences
- Un QR code rotatif, prévu à l'étape 3 pour les billets chers, ne pourra pas être dans un PDF.
- Un PDF déjà imprimé garde l'ancienne date après un changement ; son QR code reste valable.
- Pas de SMS ni de WhatsApp automatique : aucun prestataire n'est choisi.
- Le PDF n'affiche pas les lettres propres à l'éwé (ɖ, ɛ, ŋ) : sa police ne les a pas.
