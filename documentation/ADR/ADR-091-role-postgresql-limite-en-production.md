# Titre:
Rôle PostgreSQL limité pour l'API et les workers

# Status:
Accepté (29 décembre 2026), dans le lot de corrections de sécurité demandé par Godwin.

# Contexte :
Le rôle `kwaba_app`, limité à la lecture et à l'écriture de lignes, est décrit depuis le début du projet (`roles.sql`). Il n'a jamais été branché : sur les serveurs, l'API, les workers et le conteneur PostgreSQL lisent le même fichier `env/postgres.env`. L'API travaille donc avec le propriétaire de la base, qui est aussi superutilisateur. Les protections prévues contre une API compromise (journal d'activité et grand livre en ajout seul, schéma intouchable) ne tiennent pas.

# Options
Option 1 : créer le rôle à la main sur chaque serveur et changer `POSTGRES_USER`. Le conteneur PostgreSQL et les sauvegardes lisent la même variable, et les droits seraient à rejouer à la main après certaines migrations.

Option 2 : un fichier d'environnement séparé pour l'application, et les droits rejoués à chaque déploiement.

# Décision
Nous retenons l'option 2.

- **`env/postgres-app.env`** (rôle `kwaba_app` et son mot de passe) est lu par l'API et les workers. Ils ne voient plus le mot de passe du propriétaire.
- **`env/postgres.env`** (propriétaire) reste lu par PostgreSQL, les sauvegardes et le service `migrate`, qui lance les migrations et la purge du journal (ADR-025).
- **Le déploiement rejoue `roles.sql`** juste après les migrations. Le script est relançable, et couvre donc les tables créées entre-temps.
- **Passage progressif** : tant que `env/postgres-app.env` n'existe pas, le déploiement garde l'ancien rôle et l'écrit dans son journal. Le choix est noté dans `.deploy.env`, pour qu'une commande lancée à la main prenne le même.

# Conséquences :
positives (bénéfices)
- Une API compromise ne peut ni modifier le schéma, ni lire des fichiers du serveur par PostgreSQL, ni effacer ses traces ou le grand livre.
- Plus aucune étape manuelle après une migration.

négatifs (inconvénients)
- Une commande `manage.py` qui supprime des lignes en ajout seul doit passer par le service `migrate`.
- Une requête de l'application est coupée au bout de 30 secondes.

Impacts futurs
- Une nouvelle table en ajout seul s'ajoute dans `deploy/vps/postgres/roles.sql`.
