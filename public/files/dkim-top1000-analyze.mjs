// Analyze dkim-top1000-raw.json: key type and RSA modulus size per (domain, selector).
// Usage: node dkim-top1000-analyze.mjs dkim-top1000-raw.json [keys-out.json]
import { readFileSync, writeFileSync } from 'node:fs';
import { createPublicKey, createHash } from 'node:crypto';

const raw = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const tags = txt => Object.fromEntries(txt.split(';').map(p => p.trim()).filter(Boolean)
  .map(p => { const k = p.indexOf('='); return [p.slice(0, k).trim().toLowerCase(), p.slice(k + 1).replace(/\s+/g, '')]; }));

// wildcard guard: a domain answering the same record for >= 20 selectors
const perDomain = {};
for (const r of raw.records) (perDomain[r.domain] ??= []).push(r);
const wildcard = new Set(Object.entries(perDomain)
  .filter(([, rs]) => rs.length >= 20 && new Set(rs.map(r => r.txt)).size === 1).map(([d]) => d));

const keys = [];
for (const r of raw.records) {
  if (wildcard.has(r.domain)) continue;
  const t = tags(r.txt);
  const k = (t.k || 'rsa').toLowerCase();
  const p = t.p ?? '';
  let cls, bits = null;
  if (p === '') cls = 'revoked (empty p=)';
  else if (k === 'ed25519') cls = 'ed25519';
  else {
    try {
      const der = Buffer.from(p, 'base64');
      let key;
      try { key = createPublicKey({ key: der, format: 'der', type: 'spki' }); }
      catch { key = createPublicKey({ key: der, format: 'der', type: 'pkcs1' }); }
      bits = key.asymmetricKeyDetails?.modulusLength ?? null;
      cls = key.asymmetricKeyType === 'rsa' ? `rsa` : key.asymmetricKeyType;
    } catch { cls = 'malformed'; }
  }
  const fp = p ? createHash('sha256').update(p).digest('hex').slice(0, 16) : null;
  keys.push({ rank: r.rank, domain: r.domain, selector: r.selector, k, cls, bits, fp, p });
}

const bucket = x => x.cls !== 'rsa' ? x.cls : x.bits < 1024 ? 'rsa <1024' : x.bits < 2048 ? 'rsa 1024-2047' : x.bits === 2048 ? 'rsa 2048' : 'rsa >2048';
const count = arr => arr.reduce((m, x) => (m[bucket(x)] = (m[bucket(x)] || 0) + 1, m), {});

const domainsWithKey = new Set(keys.filter(x => x.p).map(x => x.domain));
console.log('wildcard domains skipped:', [...wildcard].length, [...wildcard].join(' '));
console.log('records (domain,selector) after wildcard filter:', keys.length);
console.log('domains with >=1 published key:', domainsWithKey.size, 'of', 1000);
console.log('\nper (domain,selector) record:', count(keys));
// unique keys (same p= under several selectors/domains counted once)
const uniq = new Map(); for (const x of keys) if (x.p && !uniq.has(x.fp)) uniq.set(x.fp, x);
console.log('unique keys:', uniq.size, count([...uniq.values()]));
const rsaBits = {}; for (const x of keys) if (x.cls === 'rsa') rsaBits[x.bits] = (rsaBits[x.bits] || 0) + 1;
console.log('RSA modulus sizes (records):', rsaBits);

// per-domain weakest and strongest key
const dom = {};
for (const x of keys) if (x.cls === 'rsa' || x.cls === 'ed25519') (dom[x.domain] ??= []).push(x);
const weakest = Object.values(dom).map(xs => Math.min(...xs.map(x => x.cls === 'ed25519' ? 99999 : x.bits)));
const dw = { '<1024': 0, '1024-2047': 0, '2048': 0, '>2048': 0, 'ed25519 only': 0 };
for (const b of weakest) dw[b < 1024 ? '<1024' : b < 2048 ? '1024-2047' : b === 2048 ? '2048' : b === 99999 ? 'ed25519 only' : '>2048']++;
console.log('domains by WEAKEST published key:', dw, 'total', weakest.length);
console.log('domains publishing any ed25519 key:', Object.values(dom).filter(xs => xs.some(x => x.cls === 'ed25519')).length);

// selectors
const sel = {}; for (const x of keys) if (x.p) sel[x.selector] = (sel[x.selector] || 0) + 1;
console.log('selector hits:', Object.entries(sel).sort((a, b) => b[1] - a[1]).map(e => e.join(':')).join(' '));
// 1024-bit by selector
const sel1024 = {}; for (const x of keys) if (x.cls === 'rsa' && x.bits < 2048) sel1024[x.selector] = (sel1024[x.selector] || 0) + 1;
console.log('sub-2048 RSA by selector:', Object.entries(sel1024).sort((a, b) => b[1] - a[1]).map(e => e.join(':')).join(' '));
// rank tiers
for (const [lo, hi] of [[1, 100], [101, 500], [501, 1000]]) {
  const ds = Object.entries(dom).filter(([d, xs]) => xs[0].rank >= lo && xs[0].rank <= hi);
  const weak = ds.filter(([, xs]) => xs.some(x => x.cls === 'rsa' && x.bits < 2048)).length;
  console.log(`rank ${lo}-${hi}: domains with key=${ds.length}, with any sub-2048 RSA=${weak}`);
}
console.log('sub-1024 detail:', keys.filter(x => x.cls === 'rsa' && x.bits < 1024).map(x => `${x.rank}:${x.selector}:${x.bits}`).join(' '));
console.log('other classes:', keys.filter(x => !['rsa', 'ed25519'].includes(x.cls)).map(x => `${x.rank}:${x.selector}:${x.cls}`).join(' '));
if (process.argv[3]) writeFileSync(process.argv[3], JSON.stringify(keys.map(({ p, ...rest }) => ({ ...rest, p })), null, 0));
