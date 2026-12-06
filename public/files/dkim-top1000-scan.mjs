// DKIM key survey over the Tranco top-1,000 list (K97GW), common selectors only.
// Usage: node dkim-top1000-scan.mjs tranco-K97GW-top1000.csv > dkim-top1000-raw.json
// DKIM keys live at <selector>._domainkey.<domain>; selectors are not discoverable,
// so this queries a fixed list of widely used selector names and records every
// TXT answer that looks like a DKIM key record (contains "p=").
import { Resolver } from 'node:dns/promises';
import { readFileSync } from 'node:fs';

const SELECTORS = [
  'google', 'selector1', 'selector2', 'default', 'dkim', 'mail', 'k1', 'k2', 'k3',
  's1', 's2', 'key1', 'key2', 'smtp', 'mx', 'sig1', 'everlytickey1', 'everlytickey2',
  'mandrill', 'mxvault', 'protonmail', 'protonmail2', 'protonmail3', 'zoho', 'cm',
  'pm', 'scph0', 'dkim1', 'dkim2', 'mailjet', 'smtpapi', 'amazonses', 'fm1', 'fm2',
  'fm3', 'mta', 'email', 'krs', 'pic', 'm1', 'mte1', 'mte2'
];

const domains = readFileSync(process.argv[2], 'utf8').trim().split(/\r?\n/)
  .map(l => l.split(',')).map(([rank, d]) => ({ rank: +rank, domain: d.trim() }));

const resolver = new Resolver({ timeout: 4000, tries: 2 });
resolver.setServers(['1.1.1.1', '8.8.8.8']);

const jobs = [];
for (const d of domains) for (const s of SELECTORS) jobs.push({ ...d, selector: s });

const out = [];
let errors = 0, i = 0;
async function worker() {
  while (i < jobs.length) {
    const j = jobs[i++];
    const name = `${j.selector}._domainkey.${j.domain}`;
    try {
      const recs = await resolver.resolveTxt(name);
      for (const r of recs) {
        const txt = r.join('');
        if (/(^|;)\s*p=/.test(txt)) out.push({ rank: j.rank, domain: j.domain, selector: j.selector, txt });
      }
    } catch (e) {
      if (!['ENOTFOUND', 'ENODATA'].includes(e.code)) errors++;
    }
  }
}
const t0 = Date.now();
await Promise.all(Array.from({ length: 64 }, worker));
console.error(`queries=${jobs.length} records=${out.length} errors(non-NXDOMAIN)=${errors} secs=${((Date.now() - t0) / 1000).toFixed(0)}`);
console.log(JSON.stringify({ scannedAt: new Date().toISOString(), selectors: SELECTORS, queries: jobs.length, errors, records: out }, null, 1));
