// Main phone of an entrance (ADR-077). Only its page and the files of the site: never an answer of the API.
const CACHE = "kwaba-entree";
const PAGE_WAIT_MS = 4000;

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

self.addEventListener("message", (event) => {
  const urls = event.data?.keep;
  if (!Array.isArray(urls)) return;
  event.waitUntil(keep(urls));
});

/** Files named by the page: the ones already loaded are not enough, a page opened directly asks for others. */
const filesOf = (html) => [...html.matchAll(/(?:\/_next\/)?(static\/(?:chunks|css|media)\/[^"'\\\s<>)]+\.(?:js|css|woff2)(?:\?[^"'\\\s<>)]*)?)/g)]
  .map((found) => new URL(`/_next/${found[1]}`, self.location.origin).href);

async function keep([address, ...files]) {
  const cache = await caches.open(CACHE);
  const answer = await fetch(address);
  if (!answer.ok || answer.redirected) return;
  const all = new Set([...files, ...filesOf(await answer.clone().text())]);
  const missing = await Promise.all([...all].map(async (url) => {
    // A file has a name of its own: it never changes
    if (await cache.match(url)) return false;
    const file = await fetch(url).catch(() => null);
    if (file?.ok) await cache.put(url, file);
    return !file || file.status >= 500;
  }));
  // Last: a page is kept only with its files
  if (!missing.includes(true)) await cache.put(address, answer);
}

async function page(request) {
  const cache = await caches.open(CACHE);
  const kept = await cache.match(request.url);
  if (!kept) return fetch(request);
  // A weak network must not leave a white page at the door
  const late = new Promise((resolve) => setTimeout(() => resolve(kept), PAGE_WAIT_MS));
  const fresh = fetch(request).then((answer) => (answer.status >= 500 ? kept : answer), () => kept);
  return Promise.race([fresh, late]);
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  if (request.mode === "navigate") event.respondWith(page(request));
  else if (url.pathname.startsWith("/_next/static/")) {
    event.respondWith(caches.open(CACHE).then((cache) => cache.match(request.url)).then((kept) => kept ?? fetch(request)));
  }
});
