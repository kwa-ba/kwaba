/**
 * Addresses that give access to something by themselves (contract, ticket, payment, invitation…): their last part is a
 * secret. Single list of the client, for the audience measurement (mesure-audience.ts) and the CSP reports
 * (rapport-csp.ts). The access logs of nginx and gunicorn have their own (server/config/journal_gunicorn.py).
 *
 * A new page with a [token], [jeton], [link] or [code] must be added here: secret-links.test.ts checks them all.
 */
export const SECRET_PAGES = [
  "contrat",
  "e",
  "entree",
  "entree/poste",
  "evenements/billet",
  "evenements/commande",
  "invitation",
  "mon-evenement",
  "payer",
  "payer/retour",
  "pro/invitation",
  "securite/ce-n-etait-pas-moi",
  "together/rejoindre",
];

/** The same secrets in the API routes these pages call. */
const SECRET_API_ROUTES = [
  "agenda/feed",
  "billetterie/entry",
  "billetterie/entry/links",
  "billetterie/host",
  "billetterie/invitations",
  "billetterie/orders",
  "billetterie/tickets",
  "contrats/signature",
  "etablissements/invitations",
  "ical/flux",
  "paiements/tiers",
  "voyages/invitations",
];

/** Alternatives of a regular expression, the longest first: "entree/poste" before "entree". */
export const oneOf = (paths: string[]) => `(?:${[...paths].sort((a, b) => b.length - a.length).join("|")})`;

const PAGE = new RegExp(`^((?:https?://[^/]+)?(?:/(?:fr|en))?/${oneOf(SECRET_PAGES)})/[^/]+`);
const API_ROUTE = new RegExp(`(/v1/${oneOf(SECRET_API_ROUTES)})/[^/]+`);

/** Address without its secret, for the logs. The query string and the fragment must already be gone. */
export function withoutSecret(address: string): string {
  return address.replace(PAGE, "$1/***").replace(API_ROUTE, "$1/***");
}
