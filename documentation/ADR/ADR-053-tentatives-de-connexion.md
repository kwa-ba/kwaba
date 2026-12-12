# Titre:
Tentatives de connexion : captcha après 3 échecs, blocage à 10, par couple (email, adresse IP), avec un plafond par compte

# Status:
Accepté (6 décembre 2026).

# Contexte :
Aujourd'hui, le captcha Turnstile est demandé à chaque connexion, et le compteur d'essais suit l'adresse email seule : 10 essais par fenêtre fixe de 15 minutes. Deux défauts :

- un robot qui vise l'email de Marie bloque aussi Marie, qui ne peut plus se connecter depuis son téléphone pendant 15 minutes ;
- tout le monde coche la case à chaque connexion, alors que presque toutes les connexions sont légitimes.

Au Togo, les opérateurs mobiles partagent une même adresse publique entre beaucoup de clients (ADR-044) : une limite par adresse IP seule ne convient pas non plus.

# Options
Option 1 : Ne rien changer. Le captcha reste systématique et un robot peut bloquer le vrai titulaire.

Option 2 : Compteur par couple (email, IP) seul. Le vrai titulaire n'est plus bloqué, mais un robot réparti sur 100 adresses obtient 3 essais sans captcha par adresse et 1 000 essais au total sur un compte.

Option 3 : Compteur par couple (email, IP), et en plus un plafond d'échecs par compte au-delà duquel le captcha est imposé à tous sur ce compte, sans blocage.

# Décision
Nous retenons l'option 3 (décision de Godwin du 6 décembre 2026).

- **Couple (email, IP)** :
  - captcha demandé à partir de la 4ᵉ tentative, c'est-à-dire après 3 échecs ;
  - à 10 échecs, blocage de 15 minutes (`429`, `code: "too_many_attempts"`) ;
  - fenêtre glissante : chaque tentative repousse la fin de la fenêtre de 15 minutes, et le compteur repart de zéro après 15 minutes sans tentative ou après une connexion réussie.
- **Plafond par compte** : 30 échecs en une heure, toutes adresses confondues, imposent le captcha à chaque connexion de ce compte jusqu'à la fin de l'heure. Le vrai titulaire n'est jamais bloqué, il coche seulement la case.
- **Limite par adresse** : les 60 connexions par adresse IP et par quart d'heure sont conservées.
- **Réponses** :
  - échec : `401` avec `captcha_required: true` quand la tentative suivante demandera le captcha ;
  - captcha exigé mais absent ou refusé : `400` avec `code: "captcha"`.
- **Site et application** : le widget ne s'affiche qu'à la demande du serveur. Une ancienne version de l'application, qui envoie toujours un jeton, continue de fonctionner.
- **Inscription** : le captcha y reste systématique.

# Conséquences :
positives (bénéfices)
- La personne qui se trompe une ou deux fois ne voit jamais de captcha.
- Un robot qui vise un compte ne bloque que sa propre adresse : le titulaire se connecte depuis la sienne.
- Une attaque répartie sur beaucoup d'adresses retombe sur le captcha.

négatifs (inconvénients)
- Les 3 premiers essais d'une adresse ne demandent pas de captcha : un robot sur une adresse neuve a ces 3 essais.
- Des clients d'un même opérateur derrière une adresse partagée qui visent le même compte partagent un compteur, ce qui est rare.

Impacts futurs
- Les seuils (3, 10, 30, 15 minutes, 1 heure) sont des constantes du module `users` et pourront devenir des réglages si le besoin apparaît.
