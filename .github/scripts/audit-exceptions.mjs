// Dated list of accepted advisories, shared by npm-audit.mjs and pip-audit.mjs.
// An advisory passes only if it is listed and its date is not past.
import { readFileSync } from 'node:fs';

/**
 * Reports each advisory to the GitHub log. Returns how many are accepted and whether the audit fails.
 * @param advisories [{ id, package, message }]
 */
export function checkAdvisories(advisories, ignoreFile) {
  const today = new Date().toISOString().slice(0, 10);
  const exceptions = JSON.parse(readFileSync(ignoreFile, 'utf8'));
  const used = new Set();
  let accepted = 0;
  let failed = false;

  for (const advisory of advisories) {
    const exception = exceptions.find((e) => e.id === advisory.id && e.package === advisory.package);
    if (exception) used.add(exception);
    if (!exception) {
      console.error(`::error::${advisory.message}`);
      failed = true;
    } else if (exception.until < today) {
      console.error(`::error::Exception ${advisory.id} expired on ${exception.until}: check for a fix, then remove it or push the date`);
      failed = true;
    } else {
      accepted += 1;
      console.log(`::warning::${advisory.id} (${advisory.package}) accepted until ${exception.until}: ${exception.reason}`);
    }
  }
  for (const exception of exceptions.filter((e) => !used.has(e))) {
    console.log(`::warning::Exception ${exception.id} no longer matches anything: remove it from ${ignoreFile}`);
  }
  return { accepted, failed };
}
