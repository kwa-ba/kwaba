// pip-audit with a dated list of accepted advisories (.github/security/pip-audit-ignore.json).
// Fails on any advisory that is not listed, and on any listed exception past its date.
// Usage: node pip-audit.mjs <ignore file> <requirements file>
import { spawnSync } from 'node:child_process';

import { checkAdvisories } from './audit-exceptions.mjs';

const [ignoreFile, requirementsFile] = process.argv.slice(2);
if (!ignoreFile || !requirementsFile) {
  console.error('usage: node pip-audit.mjs <ignore file> <requirements file>');
  process.exit(2);
}

function auditReport() {
  const args = ['--requirement', requirementsFile, '--progress-spinner', 'off', '--format', 'json'];
  const { stdout, stderr, error } = spawnSync('pip-audit', args, { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
  // pip-audit exits with 1 both when it finds something and when it breaks: only a report tells them apart
  if (error || !stdout.trim()) {
    console.error(`pip-audit failed: ${error?.message ?? stderr}`);
    process.exit(2);
  }
  return JSON.parse(stdout);
}

const { dependencies } = auditReport();
const skipped = dependencies.filter((dependency) => dependency.skip_reason);
for (const { name, skip_reason: reason } of skipped) console.error(`::error::${name} was not audited: ${reason}`);

const advisories = dependencies.flatMap(({ name, version, vulns = [] }) =>
  vulns.map((vulnerability) => {
    // The GHSA identifier is the stable one: pip-audit may show the CVE or the PYSEC one first
    const id = [vulnerability.id, ...vulnerability.aliases].find((e) => e.startsWith('GHSA-')) ?? vulnerability.id;
    const fix = vulnerability.fix_versions.join(', ') || 'none yet';
    return { id, package: name, message: `${name} ${version}: ${id} (fixed in: ${fix})` };
  }),
);

const { accepted, failed } = checkAdvisories(advisories, ignoreFile);
console.log(`${advisories.length} advisory(ies), ${accepted} accepted`);
process.exit(failed || skipped.length > 0 ? 1 : 0);
