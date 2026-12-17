// sd04-cache-stampede.mjs
// System Design part 4: caching, stampedes, and the stale-set race.
// Discrete-event simulation, no dependencies, deterministic seeds.
// Run: node sd04-cache-stampede.mjs   (about 10-30 seconds)
//
// Experiment 1: one hot key, five ways to refill it when it expires.
// Experiment 2: many keys loaded at the same moment, fixed TTL vs jittered TTL.
// Experiment 3: two writers and one reader racing on one key, three write paths.

// ---------- utilities ----------
function mulberry32(seed) {
  return function () {
    seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

class Heap {
  constructor() { this.a = []; this.seq = 0; }
  push(t, fn) {
    const a = this.a; const n = { t, s: this.seq++, fn }; a.push(n);
    let i = a.length - 1;
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (a[p].t < n.t || (a[p].t === n.t && a[p].s < n.s)) break;
      a[i] = a[p]; i = p;
    }
    a[i] = n;
  }
  pop() {
    const a = this.a; const top = a[0]; const last = a.pop();
    if (a.length > 0) {
      let i = 0;
      for (;;) {
        let l = 2 * i + 1, r = l + 1, m = i;
        const less = (x, y) => x.t < y.t || (x.t === y.t && x.s < y.s);
        if (l < a.length && less(a[l], m === i ? last : a[m])) m = l;
        if (r < a.length && less(a[r], m === i ? last : a[m])) m = r;
        if (m === i) break;
        a[i] = a[m]; i = m;
      }
      a[i] = last;
    }
    return top;
  }
  get size() { return this.a.length; }
}

function pct(sorted, p) {
  if (sorted.length === 0) return 0;
  const i = Math.min(sorted.length - 1, Math.floor((p / 100) * sorted.length));
  return sorted[i];
}

// A database with C connections and a FIFO queue. Each query takes a
// uniformly random 40-60 ms (ms are the time unit everywhere).
class Database {
  constructor(sim, rnd, connections, minMs, maxMs) {
    Object.assign(this, { sim, rnd, connections, minMs, maxMs });
    this.busy = 0; this.queue = []; this.queries = 0; this.maxQueue = 0;
    this.startsPerSecond = new Map();
  }
  query(done) {
    this.queries++;
    if (this.busy < this.connections) this.start(done);
    else { this.queue.push(done); this.maxQueue = Math.max(this.maxQueue, this.queue.length); }
  }
  start(done) {
    this.busy++;
    const sec = Math.floor(this.sim.now / 1000);
    this.startsPerSecond.set(sec, (this.startsPerSecond.get(sec) || 0) + 1);
    const dur = this.minMs + this.rnd() * (this.maxMs - this.minMs);
    this.sim.at(this.sim.now + dur, () => {
      this.busy--;
      if (this.queue.length) this.start(this.queue.shift());
      done();
    });
  }
}

class Sim {
  constructor() { this.h = new Heap(); this.now = 0; }
  at(t, fn) { this.h.push(t, fn); }
  run(until) {
    while (this.h.size) {
      const n = this.h.pop();
      if (n.t > until) break;
      this.now = n.t; n.fn();
    }
  }
}

// ---------- Experiment 1: one hot key ----------
// rate: requests per second for the key; ttl: seconds; servers: app servers
// (requests are spread over them at random); strategy: see below.
function hotKey(strategy, seed) {
  const RATE = 2000, TTL = 10_000, RUN = 120_000, SERVERS = 20, CONN = 8;
  const HARD_TTL = 60_000; // stale-while-revalidate keeps the old value this much longer
  const LEASE_WAIT = 10; // ms a lease loser waits before asking the cache again
  const BETA = 1;
  const rnd = mulberry32(seed);
  const sim = new Sim();
  const db = new Database(sim, mulberry32(seed + 1000), CONN, 40, 60);

  // the cache entry for the single hot key (pre-warmed at t=0)
  const entry = { present: true, expiry: TTL, hardExpiry: TTL + HARD_TTL, delta: 50, version: 0 };
  let leaseHeld = false; let refreshing = false;
  const inflight = new Array(SERVERS).fill(null); // per-server coalescing
  const lat = []; let staleServed = 0; let refreshes = 0; let retries = 0;
  // A "refresh episode" is a stretch of time with at least one database query
  // for the key in flight. Queries per episode is the stampede size.
  let inFlight = 0; let episodes = 0; let worstEpisode = 0; let thisEpisode = 0;
  const q = (done) => {
    if (inFlight === 0) { episodes++; thisEpisode = 0; }
    inFlight++; thisEpisode++; worstEpisode = Math.max(worstEpisode, thisEpisode);
    db.query(() => { inFlight--; done(); });
  };

  function fill(startedAt) {
    entry.present = true;
    entry.expiry = sim.now + TTL;
    entry.hardExpiry = sim.now + TTL + HARD_TTL;
    entry.delta = sim.now - startedAt;
    refreshes++;
  }
  function isFresh() { return entry.present && sim.now < entry.expiry; }

  function request(server, arrived) {
    const finish = () => lat.push(sim.now - arrived);
    if (strategy === 'naive') {
      if (isFresh()) return finish();
      const s = sim.now; q(() => { fill(s); finish(); });
    } else if (strategy === 'coalesce') {
      if (isFresh()) return finish();
      if (inflight[server]) { inflight[server].push(finish); return; }
      inflight[server] = [finish];
      const s = sim.now;
      q(() => { fill(s); const w = inflight[server]; inflight[server] = null; w.forEach((f) => f()); });
    } else if (strategy === 'lease') {
      const attempt = () => {
        if (isFresh()) return finish();
        if (leaseHeld) { retries++; sim.at(sim.now + LEASE_WAIT, attempt); return; }
        leaseHeld = true; const s = sim.now;
        q(() => { fill(s); leaseHeld = false; finish(); });
      };
      attempt();
    } else if (strategy === 'xfetch') {
      // Vattani et al.: recompute early if now - delta*beta*ln(rand) >= expiry
      if (entry.present && sim.now - entry.delta * BETA * Math.log(rnd()) < entry.expiry) return finish();
      const s = sim.now; q(() => { fill(s); finish(); });
    } else if (strategy === 'swr') {
      if (isFresh()) return finish();
      if (entry.present && sim.now < entry.hardExpiry) {
        staleServed++; finish();
        if (!refreshing) { refreshing = true; const s = sim.now; q(() => { fill(s); refreshing = false; }); }
        return;
      }
      const s = sim.now; q(() => { fill(s); finish(); });
    }
  }

  // Poisson arrivals
  let t = 0;
  const arrive = () => {
    request(Math.floor(rnd() * SERVERS), sim.now);
    t = sim.now - Math.log(rnd()) * (1000 / RATE);
    if (t < RUN) sim.at(t, arrive);
  };
  sim.at(0, arrive);
  sim.run(RUN + 60_000);
  lat.sort((a, b) => a - b);
  return {
    strategy, requests: lat.length, dbQueries: db.queries, refreshes,
    episodes, queriesPerEpisode: db.queries / episodes, worstEpisode, maxQueue: db.maxQueue,
    waited: lat.filter((x) => x > 0).length,
    p50: pct(lat, 50), p99: pct(lat, 99), p999: pct(lat, 99.9), max: lat[lat.length - 1],
    staleServed, retries,
  };
}

// ---------- Experiment 2: synchronized expiry ----------
// KEYS keys with Zipf(1) popularity, all loaded into the cache at t=0 (as a
// warm-up job or a restore would do). Lease-style coalescing per key, so the
// only difference is whether each TTL is fixed or jittered by +-JITTER.
function syncExpiry(jitter, seed) {
  const KEYS = 10_000, RATE = 5000, TTL = 60_000, RUN = 200_000, CONN = 16, LEASE_WAIT = 10;
  const rnd = mulberry32(seed);
  const sim = new Sim();
  const db = new Database(sim, mulberry32(seed + 1000), CONN, 15, 25);
  // Zipf CDF
  const w = []; let sum = 0;
  for (let i = 1; i <= KEYS; i++) { sum += 1 / i; w.push(sum); }
  const pick = () => {
    const x = rnd() * sum; let lo = 0, hi = KEYS - 1;
    while (lo < hi) { const m = (lo + hi) >> 1; if (w[m] < x) lo = m + 1; else hi = m; }
    return lo;
  };
  const ttl = () => TTL * (1 + jitter * (2 * rnd() - 1));
  const expiry = new Float64Array(KEYS);
  for (let k = 0; k < KEYS; k++) expiry[k] = ttl();
  const lease = new Uint8Array(KEYS);
  const lat = [];
  function request(k, arrived) {
    const attempt = () => {
      if (sim.now < expiry[k]) { lat.push(sim.now - arrived); return; }
      if (lease[k]) { sim.at(sim.now + LEASE_WAIT, attempt); return; }
      lease[k] = 1;
      db.query(() => { expiry[k] = sim.now + ttl(); lease[k] = 0; lat.push(sim.now - arrived); });
    };
    attempt();
  }
  const arrive = () => {
    request(pick(), sim.now);
    const t = sim.now - Math.log(rnd()) * (1000 / RATE);
    if (t < RUN) sim.at(t, arrive);
  };
  sim.at(0, arrive);
  sim.run(RUN + 60_000);
  lat.sort((a, b) => a - b);
  const perSec = [];
  for (let s = 0; s < RUN / 1000; s++) perSec.push(db.startsPerSecond.get(s) || 0);
  const steady = perSec.slice(150, 200);
  return {
    jitter, dbQueries: db.queries, maxQueue: db.maxQueue,
    peakQueriesPerSec: Math.max(...perSec.slice(1)),
    peakSecond: perSec.indexOf(Math.max(...perSec.slice(1)), 1),
    steadyMeanPerSec: steady.reduce((a, b) => a + b, 0) / steady.length,
    p99: pct(lat, 99), p999: pct(lat, 99.9), max: lat[lat.length - 1],
    perSec,
  };
}

// ---------- Experiment 3: the stale-set race ----------
// One key, initial value v0 in both database and cache... except the cache
// starts empty so a reader has to fill it. Two writers (v1, v2) and one
// reader start at random times within a 5 ms window. Every network hop and
// database step takes an exponential time (mean 1 ms). After everything
// settles, is the cached value different from the database value?
//   'update-set'    writer: UPDATE db, then SET cache to its own value
//   'update-delete' writer: UPDATE db, then DELETE cache  (look-aside)
//   'lease'         as update-delete, but the reader's SET carries a lease
//                   token that a DELETE invalidates (memcache leases)
function race(mode, trials, seed) {
  const rnd = mulberry32(seed);
  const hop = () => -Math.log(rnd()); // exp, mean 1 ms
  let stale = 0;
  for (let i = 0; i < trials; i++) {
    const sim = new Sim();
    let db = 0; let dbSeq = 0; // value and commit counter
    let cache = undefined; let leaseToken = 0; let nextToken = 1;
    for (const v of [1, 2]) {
      sim.at(rnd() * 5, () => {
        sim.at(sim.now + hop(), () => { // UPDATE committed
          db = v; dbSeq++;
          sim.at(sim.now + hop(), () => { // cache operation arrives
            if (mode === 'update-set') cache = v;
            else { cache = undefined; leaseToken = 0; } // delete invalidates any lease
          });
        });
      });
    }
    sim.at(rnd() * 5, () => { // reader: GET misses (cache starts empty)
      sim.at(sim.now + hop(), () => {
        let token = 0;
        if (cache === undefined && mode === 'lease') { token = leaseToken = nextToken++; }
        if (cache !== undefined) return; // hit, nothing to fill
        sim.at(sim.now + hop(), () => { // SELECT reads the current value
          const seen = db;
          sim.at(sim.now + hop(), () => { // SET arrives at the cache
            if (mode === 'lease') { if (token === leaseToken) { cache = seen; leaseToken = 0; } }
            else cache = seen;
          });
        });
      });
    });
    sim.run(1e9);
    if (cache !== undefined && cache !== db) stale++;
  }
  return { mode, trials, stale, staleRate: stale / trials };
}

// ---------- run ----------
const f = (x, d = 1) => (typeof x === 'number' ? x.toFixed(d) : x);
console.log('sd04-cache-stampede.mjs', new Date().toISOString(), process.version, process.platform);
console.log('\nExperiment 1: one hot key, 2,000 req/s, TTL 10 s, 120 s, 20 app servers, DB 8 connections x 40-60 ms');
console.log('Seeds 1-3; each row is the mean of three runs (worstEpisode, maxDbQueue and maxms are the max of three).\n"waited" = requests that did not get an immediate answer from the cache.');
console.log('strategy   dbQueries  episodes  queries/episode  worstEpisode  maxDbQueue  waited  p99.9ms  maxms  staleServed  leaseRetries');
const exp1 = {};
for (const s of ['naive', 'coalesce', 'lease', 'xfetch', 'swr']) {
  const runs = [1, 2, 3].map((seed) => hotKey(s, seed));
  const mean = (k) => runs.reduce((a, r) => a + r[k], 0) / runs.length;
  const mx = (k) => Math.max(...runs.map((r) => r[k]));
  exp1[s] = { q: mean('dbQueries'), r: mean('episodes'), qpr: mean('queriesPerEpisode'), we: mx('worstEpisode'), waited: mean('waited'), mq: mx('maxQueue'), p50: mean('p50'), p99: mean('p99'), p999: mean('p999'), max: mx('max'), stale: mean('staleServed'), retries: mean('retries') };
  const e = exp1[s];
  console.log(`${s.padEnd(10)} ${f(e.q, 0).padStart(9)}  ${f(e.r, 1).padStart(8)}  ${f(e.qpr, 1).padStart(15)}  ${f(e.we, 0).padStart(12)}  ${f(e.mq, 0).padStart(10)}  ${f(e.waited, 0).padStart(6)}  ${f(e.p999, 1).padStart(7)}  ${f(e.max, 0).padStart(5)}  ${f(e.stale, 0).padStart(11)}  ${f(e.retries, 0).padStart(12)}`);
}

console.log('\nExperiment 2: 10,000 keys (Zipf 1), 5,000 req/s, all loaded at t=0, TTL 60 s, DB 16 connections x 15-25 ms (~800 queries/s), per-key lease');
console.log('jitter  dbQueries  peakQ/s  atSecond  steadyQ/s(150-200s)  maxDbQueue  p99ms  p99.9ms  maxms');
const exp2 = {};
for (const j of [0, 0.1]) {
  const r = syncExpiry(j, 7);
  exp2[j] = r;
  console.log(`${(j * 100).toFixed(0).padStart(4)}%  ${String(r.dbQueries).padStart(9)}  ${String(r.peakQueriesPerSec).padStart(7)}  ${String(r.peakSecond).padStart(8)}  ${f(r.steadyMeanPerSec).padStart(19)}  ${String(r.maxQueue).padStart(10)}  ${f(r.p99).padStart(5)}  ${f(r.p999).padStart(7)}  ${f(r.max, 0).padStart(5)}`);
}
console.log('DB queries started per second, seconds 50-80 and 110-140:');
for (const j of [0, 0.1]) {
  console.log(`  jitter ${(j * 100).toFixed(0)}%  s50-80: ${exp2[j].perSec.slice(50, 81).join(' ')}`);
  console.log(`  jitter ${(j * 100).toFixed(0)}%  s110-140: ${exp2[j].perSec.slice(110, 141).join(' ')}`);
}

console.log('\nExperiment 3: stale-set race, 2 writers + 1 reader within 5 ms, exponential 1 ms hops, 200,000 trials');
console.log('mode           stale  rate');
for (const m of ['update-set', 'update-delete', 'lease']) {
  const r = race(m, 200_000, 11);
  console.log(`${m.padEnd(14)} ${String(r.stale).padStart(5)}  ${(r.staleRate * 100).toFixed(2)}%`);
}
