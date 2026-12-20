// sd05-cdn-edge.mjs
// System Design part 5: CDNs and the edge.
// Simulates a CDN in front of one origin and counts what reaches the origin.
//
//   Experiment 1: origin load vs number of PoPs, with and without a shield tier
//   Experiment 2: one hot object with a 2 s TTL, request collapsing on/off
//   Experiment 3: cache-key fragmentation from an ignored query parameter
//   Arithmetic:   time to first byte, direct vs through an edge (assumed RTTs)
//
// No dependencies, no network. Run: node sd05-cdn-edge.mjs
// Everything is simulated; see the "How I measured this" section of the post.

// ---------- helpers ----------
function mulberry32(seed) {
  let a = seed >>> 0;
  return function () {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function zipfCdf(n, alpha) {
  const cdf = new Float64Array(n);
  let sum = 0;
  for (let i = 0; i < n; i++) {
    sum += 1 / Math.pow(i + 1, alpha);
    cdf[i] = sum;
  }
  for (let i = 0; i < n; i++) cdf[i] /= sum;
  return cdf;
}

function sampleZipf(cdf, u) {
  let lo = 0, hi = cdf.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (cdf[mid] < u) lo = mid + 1; else hi = mid;
  }
  return lo;
}

// One cache (an edge PoP or the shield). LRU by object count.
// Each entry: { availableAt, expiresAt }. availableAt > now means the fill
// from upstream is still in flight (a pending fetch).
class Cache {
  constructor(capacity) {
    this.capacity = capacity;
    this.map = new Map();
    this.hits = 0;
    this.misses = 0; // requests that sent a fetch upstream
    this.collapsed = 0; // requests that waited on someone else's fetch
  }
  touch(key, entry) {
    this.map.delete(key);
    this.map.set(key, entry);
    if (this.map.size > this.capacity) {
      const oldest = this.map.keys().next().value;
      this.map.delete(oldest);
    }
  }
}

// Look up `key` at time `t` in the cache at tiers[level].
// Returns the expiresAt of the copy the caller gets (so a lower tier can
// inherit the remaining freshness, as the Age header makes it do), and
// counts origin fetches in stats.originFetches.
function lookup(tiers, level, key, t, cfg, stats) {
  if (level === tiers.length) {
    // the origin: always has a fresh copy, generated now
    stats.originFetches++;
    return t + cfg.ttl;
  }
  const cache = tiers[level];
  const e = cache.map.get(key);
  if (e && e.availableAt <= t && e.expiresAt > t) {
    cache.hits++;
    cache.touch(key, e);
    return e.expiresAt;
  }
  if (e && e.availableAt > t && cfg.collapse) {
    // a fetch for this key is already in flight: wait for it
    cache.collapsed++;
    return e.expiresAt;
  }
  cache.misses++;
  const fetchLatency = level === tiers.length - 1 ? cfg.originLatency : cfg.tierLatency;
  const exp = lookup(tiers, level + 1, key, t + fetchLatency / 2, cfg, stats);
  const fill = { availableAt: t + fetchLatency, expiresAt: exp };
  if (!e || e.availableAt <= t || e.expiresAt <= t) cache.touch(key, fill);
  return exp;
}

// ---------- Experiment 1 and 3: a catalog behind many PoPs ----------
function runCatalog({ pops, shield, variants = 1, seed = 1 }) {
  const cfg = {
    objects: 100_000, alpha: 0.8, rate: 2000, seconds: 1200,
    ttl: 300, edgeCapacity: 20_000, shieldCapacity: 20_000,
    originLatency: 0.08, tierLatency: 0.02, collapse: true,
  };
  const rnd = mulberry32(seed);
  const cdf = zipfCdf(cfg.objects, cfg.alpha);
  const edges = Array.from({ length: pops }, () => new Cache(cfg.edgeCapacity));
  const shieldCache = shield ? new Cache(cfg.shieldCapacity) : null;
  const stats = { originFetches: 0 };
  const total = cfg.rate * cfg.seconds;
  const warmup = cfg.rate * 300; // ignore the first 5 minutes (cold caches)
  let edgeHits = 0, counted = 0, originAtWarm = 0;
  for (let i = 0; i < total; i++) {
    const t = i / cfg.rate;
    if (i === warmup) originAtWarm = stats.originFetches;
    let key = sampleZipf(cdf, rnd());
    if (variants > 1) key = key * 1000 + Math.floor(rnd() * variants);
    const edge = edges[Math.floor(rnd() * pops)];
    const tiers = shieldCache ? [edge, shieldCache] : [edge];
    const before = edge.hits;
    lookup(tiers, 0, key, t, cfg, stats);
    if (i >= warmup) {
      counted++;
      if (edge.hits > before) edgeHits++;
    }
  }
  const measuredSeconds = cfg.seconds - 300;
  const originRps = (stats.originFetches - originAtWarm) / measuredSeconds;
  return {
    edgeHitPct: (100 * edgeHits) / counted,
    originRps,
    offloadPct: 100 * (1 - originRps / cfg.rate),
  };
}

// ---------- Experiment 2: one hot object ----------
function runHotObject({ collapse, shield, seed = 2 }) {
  const cfg = {
    rate: 20_000, seconds: 120, pops: 64, ttl: 2,
    originLatency: 0.2, tierLatency: 0.03, collapse,
  };
  const rnd = mulberry32(seed);
  const edges = Array.from({ length: cfg.pops }, () => new Cache(10));
  const shieldCache = shield ? new Cache(10) : null;
  const stats = { originFetches: 0 };
  let t = 0;
  const perWindow = new Map(); // origin fetches per TTL window
  while (t < cfg.seconds) {
    t += -Math.log(1 - rnd()) / cfg.rate; // Poisson arrivals
    const edge = edges[Math.floor(rnd() * cfg.pops)];
    const tiers = shieldCache ? [edge, shieldCache] : [edge];
    const before = stats.originFetches;
    lookup(tiers, 0, 'manifest.m3u8', t, cfg, stats);
    if (stats.originFetches > before) {
      const w = Math.floor(t / cfg.ttl);
      perWindow.set(w, (perWindow.get(w) || 0) + (stats.originFetches - before));
    }
  }
  const counts = [...perWindow.values()];
  return {
    originTotal: stats.originFetches,
    perExpiryMean: counts.reduce((a, b) => a + b, 0) / counts.length,
    perExpiryMax: Math.max(...counts),
  };
}

// ---------- Arithmetic: time to first byte ----------
function ttfb({ rttClient, rttUpstream, hit }) {
  // new connection: TCP handshake (1 RTT) + TLS 1.3 handshake (1 RTT) + request/response (1 RTT)
  const clientSide = 3 * rttClient;
  // on a miss the edge reuses a warm connection upstream: one more round trip
  return clientSide + (hit ? 0 : rttUpstream);
}

// ---------- run ----------
const fmt = (x, d = 1) => x.toFixed(d);
const out = [];
const log = (s = '') => { out.push(s); console.log(s); };

log('sd05-cdn-edge.mjs  node ' + process.version + '  ' + new Date().toISOString());
log();
log('Experiment 1: 100,000 objects, Zipf alpha 0.8, 2,000 req/s, TTL 300 s,');
log('every cache (each edge PoP and the shield) holds 20,000 objects, 20 min (first 5 min ignored)');
log('pops  shield  edge_hit%  origin_req/s  offload%');
for (const pops of [1, 8, 32, 128]) {
  for (const shield of [false, true]) {
    const r = runCatalog({ pops, shield });
    log(`${String(pops).padStart(4)}  ${shield ? 'yes   ' : 'no    '}  ${fmt(r.edgeHitPct).padStart(9)}  ${fmt(r.originRps).padStart(12)}  ${fmt(r.offloadPct).padStart(8)}`);
  }
}
log();
log('Experiment 2: one object, 20,000 req/s over 64 PoPs, TTL 2 s, origin fetch 200 ms, 120 s');
log('collapse  shield  origin_total  per_expiry_mean  per_expiry_max');
for (const [collapse, shield] of [[false, false], [true, false], [false, true], [true, true]]) {
  const r = runHotObject({ collapse, shield });
  log(`${collapse ? 'yes     ' : 'no      '}  ${shield ? 'yes   ' : 'no    '}  ${String(r.originTotal).padStart(12)}  ${fmt(r.perExpiryMean).padStart(15)}  ${String(r.perExpiryMax).padStart(14)}`);
}
log();
log('Experiment 3: as experiment 1 with 32 PoPs and a shield, plus a query parameter');
log('with k equally likely values that the cache key includes (k = 1 means ignored)');
log('k   edge_hit%  origin_req/s  offload%');
for (const k of [1, 3, 10, 30]) {
  const r = runCatalog({ pops: 32, shield: true, variants: k });
  log(`${String(k).padStart(2)}  ${fmt(r.edgeHitPct).padStart(9)}  ${fmt(r.originRps).padStart(12)}  ${fmt(r.offloadPct).padStart(8)}`);
}
log();
log('Arithmetic: time to first byte on a new connection (arithmetic, not simulated)');
log("client-origin and edge-origin RTT 217 ms (part 1's measured round trip to Seoul), client-edge RTT 10 ms (assumed); the edge keeps a warm connection to the origin");
log(`direct to origin:      ${(ttfb({ rttClient: 0.217, rttUpstream: 0, hit: true }) * 1000).toFixed(0)} ms`);
log(`edge, cache hit:       ${(ttfb({ rttClient: 0.01, rttUpstream: 0.217, hit: true }) * 1000).toFixed(0)} ms`);
log(`edge, cache miss:      ${(ttfb({ rttClient: 0.01, rttUpstream: 0.217, hit: false }) * 1000).toFixed(0)} ms`);

import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
const here = dirname(fileURLToPath(import.meta.url));
writeFileSync(join(here, 'sd05-cdn-edge-output.txt'), out.join('\n') + '\n');
