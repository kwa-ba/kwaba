/** Worker of the main phone (public/entree-sw.js): the page opens again without network, after a lock or a reload. */
const WORKER = "/entree-sw.js";
/** The page is reached from /entree/<link>, without a reload: the scope must hold both. */
const SCOPE = "/entree/";

/** The page is not taken again at each new list, but often enough to repair a copy cut short. */
const AGAIN_MS = 120_000;
let asked = { files: 0, at: 0 };

export async function keepPage() {
  if (!("serviceWorker" in navigator)) return;
  try {
    await navigator.serviceWorker.register(WORKER, { scope: SCOPE });
    const { active } = await navigator.serviceWorker.ready;
    const files = performance.getEntriesByType("resource").map((e) => e.name).filter((url) => url.startsWith(`${location.origin}/_next/static/`));
    if (!active || (files.length === asked.files && Date.now() - asked.at < AGAIN_MS)) return;
    asked = { files: files.length, at: Date.now() };
    active.postMessage({ keep: [location.href, ...new Set(files)] });
  } catch {
    // Without it the open page still works alone; only a reload needs the network
  }
}

export async function forgetPage() {
  if (!("serviceWorker" in navigator)) return;
  const registration = await navigator.serviceWorker.getRegistration(SCOPE).catch(() => undefined);
  if (!registration?.active?.scriptURL.endsWith(WORKER)) return;
  await registration.unregister();
  await caches.delete("kwaba-entree").catch(() => undefined);
}
