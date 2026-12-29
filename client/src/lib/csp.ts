const isDev = process.env.NODE_ENV !== "production";

// Google Analytics, loaded only after consent (lib/mesure-audience.ts). Wildcards: Google answers from regional hosts.
const GOOGLE_ANALYTICS_IMAGES = "https://*.google-analytics.com https://*.googletagmanager.com";
const GOOGLE_ANALYTICS_ENVOIS = `${GOOGLE_ANALYTICS_IMAGES} https://*.analytics.google.com`;

/** Receives the browsers' violation reports (app/api/csp-report, with an exact location in nginx). */
export const RAPPORTS_CSP = "/api/csp-report";

/**
 * Origin of the API when it is not the site's own (development: Django on its port). In preprod and production the API
 * and the photos are served under the site itself, already allowed by 'self'.
 */
function apiOrigin(): string {
  try {
    return process.env.NEXT_PUBLIC_API_URL ? new URL(process.env.NEXT_PUBLIC_API_URL).origin : "";
  } catch {
    return "";
  }
}

/**
 * Content security policy: the browser only loads what comes from these origins. Limits the impact of an XSS flaw (no
 * injected script, no data sent to an unknown server).
 *
 * With a nonce (pages, middleware.ts): only the scripts carrying the nonce of this response run, then the ones they load
 * themselves ('strict-dynamic': Next.js chunks, Google sign-in, Turnstile, Google Analytics). Current browsers ignore 'self', the hosts and
 * 'unsafe-inline' next to these two, which only remain for older browsers.
 * `audience`: false for the pages that are not measured (back-office, agents' space). Google's hosts are wide, an injected
 * script could send data to an account of its own through them: closed where the team reads personal data.
 * Without a nonce (/api/, next.config.ts): those answers are data, no inline script has to run.
 */
export function politiqueCsp(nonce?: string, { audience = true } = {}): string {
  const scripts = nonce
    ? `'nonce-${nonce}' 'strict-dynamic' 'self' 'unsafe-inline' https://accounts.google.com/gsi/client https://challenges.cloudflare.com https://www.googletagmanager.com`
    : "'self'";
  const images = audience ? GOOGLE_ANALYTICS_IMAGES : "";
  const envois = audience ? GOOGLE_ANALYTICS_ENVOIS : "";
  return [
    "default-src 'self'",
    `script-src ${scripts}${isDev ? " 'unsafe-eval'" : ""}`,
    // Inline styles remain allowed (next-themes, sonner, style props): a nonce here would disable 'unsafe-inline'
    "style-src 'self' 'unsafe-inline' https://accounts.google.com/gsi/style",
    // Photos: site and API (R2 storage is served under /photos/), Google avatars, Unsplash (backgrounds in the code and
    // seeded experiences). Same hosts as IMAGES_HOTES_AUTORISES on the API. Never "https:": a script could send data to
    // any site through the address of an image.
    `img-src 'self' data: blob: ${apiOrigin()} https://*.googleusercontent.com https://images.unsplash.com ${images}${isDev ? " http: https:" : ""}`,
    // Recorded voices of the invitations
    `media-src 'self' ${apiOrigin()}${isDev ? " http: https:" : ""}`,
    "font-src 'self' data:",
    // The browser only calls the site (the API is reached through the Next.js server, app/api/proxy), the map tiles and
    // the audience measurement
    `connect-src 'self' https://accounts.google.com https://tiles.openfreemap.org ${envois}${isDev ? " ws:" : ""}`,
    // MapLibre draws the map in a worker, published with the site
    "worker-src 'self'",
    "frame-src https://accounts.google.com https://challenges.cloudflare.com",
    "frame-ancestors 'none'",
    "object-src 'none'",
    "base-uri 'self'",
    // Payments (FedaPay, PayPal) go through redirects, not forms: only the site itself receives
    "form-action 'self'",
    ...(isDev ? [] : ["upgrade-insecure-requests"]),
    // report-to for Chromium, report-uri for Firefox and Safari. Named in Reporting-Endpoints (next.config.ts).
    ...(nonce ? [`report-uri ${RAPPORTS_CSP}`, "report-to csp"] : []),
  ].join("; ");
}
