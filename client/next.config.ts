import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";
import { politiqueCsp, RAPPORTS_CSP } from "./src/lib/csp";

// HSTS, X-Content-Type-Options and Referrer-Policy are set by nginx for the whole site (deploy/vps/nginx):
// repeating them here would send them twice.
// geolocation: the host can place a listing from where they stand (features/carte), the agent measures it at the visit
const permissions = (camera: string) => `${camera}, microphone=(), geolocation=(self), payment=(), usb=()`;
const securityHeaders = [
  { key: "Reporting-Endpoints", value: `csp="${RAPPORTS_CSP}"` },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Permissions-Policy", value: permissions("camera=()") },
  // The Google Identity Services window must be able to talk to the page (sign-in popup)
  { key: "Cross-Origin-Opener-Policy", value: "same-origin-allow-popups" },
];

const nextConfig: NextConfig = {
  output: "standalone",
  // No "X-Powered-By: Next.js" header nor public source maps in production
  poweredByHeader: false,
  productionBrowserSourceMaps: false,
  // Only bundles the Phosphor icons actually imported
  experimental: { optimizePackageImports: ["@phosphor-icons/react"] },
  async headers() {
    return [
      { source: "/:path*", headers: securityHeaders },
      // Reception of an event (ADR-073): the only pages that read QR codes. The last rule wins for the same header.
      { source: "/entree/:path*", headers: [{ key: "Permissions-Policy", value: permissions("camera=(self)") }] },
      // Pages get their CSP from middleware.ts, with a nonce for each response. Never here for every path: the browser
      // would enforce both policies, and this one blocks the scripts of the pages.
      { source: "/api/:path*", headers: [{ key: "Content-Security-Policy", value: politiqueCsp() }] },
      // Home page photos kept a week by the browser (Next.js serves public/ with max-age=0).
      // To change a photo, give it a new name: otherwise the old one would stay in the cache.
      { source: "/accueil/:fichier*", headers: [{ key: "Cache-Control", value: "public, max-age=604800, stale-while-revalidate=86400" }] },
    ];
  },
};

export default createNextIntlPlugin("./src/i18n/request.ts")(nextConfig);
