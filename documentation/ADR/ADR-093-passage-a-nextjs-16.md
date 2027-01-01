# Titre:
Passage du site à Next.js 16

# Status:
Proposé (29 décembre 2026).

# Contexte :
Next.js 15 ne reçoit plus de correctifs de sécurité après le 31 janvier 2027. Le site lui confie des contrôles sensibles : politique de sécurité (CSP), redirection vers la connexion, relais `/api/proxy`.

# Options
Option 1 : rester en 15 après l'échéance. Une faille du framework resterait ouverte.

Option 2 : passer en 16, avec le minimum de changements imposés.

# Décision
Nous retenons l'option 2, sans adopter les nouveautés facultatives (nouveau cache, compilateur React).

- `middleware.ts` devient `proxy.ts`, avec le même contenu. Il s'exécute maintenant dans Node.js, et non plus dans l'environnement `edge`.
- Turbopack construit le site : c'est le choix par défaut de cette version.
- `data-scroll-behavior="smooth"` sur la page garde le retour en haut immédiat au changement de page.
- `next build` ne lance plus le lint, que la CI exécute déjà à part.

# Conséquences :
positives (bénéfices)
- Les correctifs de sécurité continuent.

négatifs (inconvénients)
- Navigateurs trop anciens abandonnés : il faut Chrome 111 ou Safari 16.4 au minimum (mars 2023).

Impacts futurs
- Le passage à une version majeure suivante rejoue les mêmes requêtes sur `proxy.ts` et `/api/proxy`.
