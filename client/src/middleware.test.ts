import { readdirSync } from "node:fs";
import { join } from "node:path";
import { unstable_doesMiddlewareMatch } from "next/experimental/testing/server";
import { describe, expect, it, vi } from "vitest";
import { config } from "./middleware";

// Only the matcher is tested: what the middleware loads (session, languages) stays out
vi.mock("next-auth/jwt", () => ({ getToken: vi.fn() }));
vi.mock("next-intl/middleware", () => ({ default: () => vi.fn() }));
vi.mock("@/i18n/routing", () => ({ routing: { locales: ["fr", "en"], defaultLocale: "fr" } }));

const covered = (url: string) => unstable_doesMiddlewareMatch({ config, nextConfig: {}, url });

const PUBLIC = join(__dirname, "..", "public");

/** Addresses of the files of public/, the documentation aside. */
function publicFiles(folder = ""): string[] {
  return readdirSync(join(PUBLIC, folder), { withFileTypes: true }).flatMap((entry) => {
    const path = `${folder}/${entry.name}`;
    if (entry.isDirectory()) return publicFiles(path);
    return entry.name.endsWith(".md") ? [] : [path];
  });
}

describe("middleware matcher", () => {
  it.each([
    "/", "/en", "/experiences", "/backoffice", "/backoffice/a.b", "/agent/mission/x/a.b", "/contrat/a.b", "/fr/contrat/a.b",
    "/en/hebergements/a.b", "/payer/jeton.png", "/experiences/a.b", "/brand/a/b.html", "/robots.txt/a", "/apiculture",
  ])("covers the page %s: CSP and sign-in check", (url) => {
    expect(covered(url)).toBe(true);
  });

  it.each(publicFiles())("lets the public file %s through", (url) => {
    expect(covered(url)).toBe(false);
  });

  it.each([
    "/api/auth/session", "/api/proxy/v1/site/", "/_next/static/chunks/a.js", "/_next/image", "/favicon.ico", "/icon.svg",
    "/robots.txt", "/sitemap.xml", "/.well-known/assetlinks.json",
  ])("leaves %s alone", (url) => {
    expect(covered(url)).toBe(false);
  });
});
