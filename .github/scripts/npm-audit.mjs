// npm audit with a dated list of accepted advisories (.github/security/npm-audit-ignore.json).
// Fails on any high or critical advisory that is not listed, and on any listed exception past its date.
// Usage, from the npm project folder: node npm-audit.mjs <ignore file> [<npm audit JSON report>]
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';

import { checkAdvisories } from './audit-exceptions.mjs';

const BLOCKING = new Set(['high', 'critical']);
const [ignoreFile, reportFile] = process.argv.slice(2);
if (!ignoreFile) {
  console.error('usage: node npm-audit.mjs <ignore file> [<npm audit JSON report>]');
  process.exit(2);
}

function auditReport() {
  if (reportFile) return readFileSync(reportFile, 'utf8');
  try {
    return execFileSync('npm', ['audit', '--omit=dev', '--json'], { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
  } catch (error) {
    // npm audit exits with 1 when it finds something: the report is still on stdout
    if (error.stdout) return error.stdout;
    throw error;
  }
}

const report = JSON.parse(auditReport());
if (report.error) {
  console.error(`npm audit failed: ${report.error.summary ?? JSON.stringify(report.error)}`);
  process.exit(2);
}

// Each advisory once, whatever the number of packages that pull it
const advisories = new Map();
for (const vulnerability of Object.values(report.vulnerabilities ?? {})) {
  for (const via of vulnerability.via) {
    if (typeof via === 'object' && BLOCKING.has(via.severity)) {
      const id = via.url.split('/').pop();
      advisories.set(id, { id, package: via.name, message: `${via.severity} ${via.name}: ${via.title} (${via.url})` });
    }
  }
}

const { accepted, failed } = checkAdvisories([...advisories.values()], ignoreFile);
console.log(`${advisories.size} high or critical advisory(ies), ${accepted} accepted`);
process.exit(failed ? 1 : 0);
