// sd08-consistent-hashing.mjs
// System Design part 8: sharding and consistent hashing.
// Measures, on 1,000,000 synthetic keys:
//   1. how many keys move when a cluster grows from N to N+1 shards
//      (hash mod N, a hash ring with 1/16/256 tokens per node, jump consistent hash,
//      rendezvous hashing, fixed slots like Redis Cluster)
//   2. how evenly keys spread over 10 nodes as tokens per node grows
//   3. where a removed node's keys go
//   4. how much traffic the hottest shard gets when requests follow a Zipf law,
//      as the number of shards grows
//   5. lookup cost per key for each scheme
// No dependencies, no network. Run: node sd08-consistent-hashing.mjs
// Everything is deterministic (fixed seeds) except the timings in experiment 5.

const KEYS = 1_000_000;

// ---------- hashing ----------
// MurmurHash3 x86 32-bit, for strings. Good enough distribution for this purpose.
function murmur3(str, seed = 0) {
  let h = seed >>> 0;
  const len = str.length;
  let i = 0;
  while (i + 4 <= len) {
    let k =
      (str.charCodeAt(i) & 0xff) |
      ((str.charCodeAt(i + 1) & 0xff) << 8) |
      ((str.charCodeAt(i + 2) & 0xff) << 16) |
      ((str.charCodeAt(i + 3) & 0xff) << 24);
    k = Math.imul(k, 0xcc9e2d51);
    k = (k << 15) | (k >>> 17);
    k = Math.imul(k, 0x1b873593);
    h ^= k;
    h = (h << 13) | (h >>> 19);
    h = (Math.imul(h, 5) + 0xe6546b64) | 0;
    i += 4;
  }
  let k = 0;
  switch (len & 3) {
    case 3: k ^= (str.charCodeAt(i + 2) & 0xff) << 16; // fallthrough
    case 2: k ^= (str.charCodeAt(i + 1) & 0xff) << 8; // fallthrough
    case 1:
      k ^= str.charCodeAt(i) & 0xff;
      k = Math.imul(k, 0xcc9e2d51);
      k = (k << 15) | (k >>> 17);
      k = Math.imul(k, 0x1b873593);
      h ^= k;
  }
  h ^= len;
  return fmix32(h);
}
function fmix32(h) {
  h ^= h >>> 16;
  h = Math.imul(h, 0x85ebca6b);
  h ^= h >>> 13;
  h = Math.imul(h, 0xc2b2ae35);
  h ^= h >>> 16;
  return h >>> 0;
}

// Precompute two independent 32-bit hashes per key.
const keyName = (i) => `user:${i}`;
const H1 = new Uint32Array(KEYS);
const H2 = new Uint32Array(KEYS);
for (let i = 0; i < KEYS; i++) {
  const s = keyName(i);
  H1[i] = murmur3(s, 0);
  H2[i] = murmur3(s, 0x9747b28c);
}
const H64 = (i) => (BigInt(H1[i]) << 32n) | BigInt(H2[i]);

// ---------- schemes ----------
// Each scheme: build(nodes) -> lookup(i) returning a node id (integer).
// Nodes are named integers; a grown cluster keeps old ids and adds new ones.

function modN(n) {
  return (i) => H1[i] % n;
}

// Hash ring (Karger et al. / Dynamo strategy 1): each node gets `tokens` random points.
function ring(nodeIds, tokens, seed = 1) {
  const pts = [];
  for (const id of nodeIds) {
    for (let t = 0; t < tokens; t++) pts.push([murmur3(`node-${id}#${t}`, seed), id]);
  }
  pts.sort((a, b) => a[0] - b[0]);
  const pos = Uint32Array.from(pts, (p) => p[0]);
  const owner = Int32Array.from(pts, (p) => p[1]);
  const m = pos.length;
  return {
    size: m,
    lookup: (i) => {
      const h = H1[i];
      let lo = 0, hi = m; // first pos >= h
      while (lo < hi) {
        const mid = (lo + hi) >>> 1;
        if (pos[mid] < h) lo = mid + 1;
        else hi = mid;
      }
      return owner[lo === m ? 0 : lo];
    },
  };
}

// Jump consistent hash, Lamping and Veach 2014, figure 1, in BigInt.
const MASK64 = (1n << 64n) - 1n;
function jump(n) {
  return (i) => {
    let key = H64(i);
    let b = -1, j = 0;
    while (j < n) {
      b = j;
      key = (key * 2862933555777941757n + 1n) & MASK64;
      j = Math.floor((b + 1) * (2147483648 / (Number(key >> 33n) + 1)));
    }
    return b;
  };
}

// Rendezvous (highest random weight) hashing: score every node, pick the max.
function rendezvous(nodeIds) {
  const nh = nodeIds.map((id) => murmur3(`node-${id}`, 7));
  return (i) => {
    const h = H1[i];
    let best = -1, bestId = -1;
    for (let k = 0; k < nh.length; k++) {
      const w = fmix32((h ^ nh[k]) >>> 0);
      if (w > best) { best = w; bestId = nodeIds[k]; }
    }
    return bestId;
  };
}

// Fixed slots (Redis Cluster style): key -> slot = hash mod 16384, slot -> node table.
// Growing moves just enough slots to the new node to even out the counts.
const SLOTS = 16384;
function slotsInitial(n) {
  const table = new Int32Array(SLOTS);
  for (let s = 0; s < SLOTS; s++) table[s] = Math.floor((s * n) / SLOTS);
  return table;
}
function slotsGrow(table, newId, nAfter) {
  const t = Int32Array.from(table);
  const target = Math.floor(SLOTS / nAfter);
  const owned = new Map();
  for (let s = 0; s < SLOTS; s++) {
    if (!owned.has(t[s])) owned.set(t[s], []);
    owned.get(t[s]).push(s);
  }
  // take one slot at a time from whichever node currently owns the most
  for (let moved = 0; moved < target; moved++) {
    let fullest = null;
    for (const [o, list] of owned) if (!fullest || list.length > owned.get(fullest).length) fullest = o;
    t[owned.get(fullest).pop()] = newId;
  }
  return t;
}
const slotLookup = (table) => (i) => table[H1[i] % SLOTS];

// ---------- helpers ----------
function assign(lookup) {
  const a = new Int32Array(KEYS);
  for (let i = 0; i < KEYS; i++) a[i] = lookup(i);
  return a;
}
function moveStats(before, after, newIds) {
  let moved = 0, movedToNew = 0;
  const newSet = new Set(newIds);
  for (let i = 0; i < KEYS; i++) {
    if (before[i] !== after[i]) {
      moved++;
      if (newSet.has(after[i])) movedToNew++;
    }
  }
  return { moved: moved / KEYS, oldToOld: (moved - movedToNew) / KEYS };
}
function loadStats(a, nodeIds) {
  const c = new Map(nodeIds.map((id) => [id, 0]));
  for (let i = 0; i < KEYS; i++) c.set(a[i], c.get(a[i]) + 1);
  const v = [...c.values()];
  const mean = KEYS / nodeIds.length;
  const max = Math.max(...v), min = Math.min(...v);
  const sd = Math.sqrt(v.reduce((s, x) => s + (x - mean) ** 2, 0) / v.length);
  return { maxOverMean: max / mean, minOverMean: min / mean, cv: sd / mean };
}
const pct = (x) => (x * 100).toFixed(2) + '%';
const f3 = (x) => x.toFixed(3);
const range = (a, b) => Array.from({ length: b - a }, (_, k) => a + k);
const median = (xs) => { const s = [...xs].sort((a, b) => a - b); return s[Math.floor(s.length / 2)]; };

console.log(`sd08-consistent-hashing.mjs, Node ${process.version}, ${KEYS.toLocaleString()} keys "user:0".."user:${KEYS - 1}"`);
console.log('');

// ---------- experiment 1: growing N -> N+1 ----------
console.log('== Experiment 1: keys that move when the cluster grows from N to N+1 ==');
console.log('ideal = 1/(N+1). "old->old" = keys that moved between two old nodes (wasted moves).');
for (const N of [4, 10, 100]) {
  const oldIds = range(0, N), newIds = range(0, N + 1);
  const ideal = 1 / (N + 1);
  console.log(`\nN = ${N} -> ${N + 1}, ideal ${pct(ideal)}`);
  const rows = [];
  const run = (name, b, a, extra = '') => {
    const s = moveStats(assign(b), assign(a), [N]);
    rows.push([name, s.moved, s.oldToOld]);
    console.log(`  ${name.padEnd(28)} moved ${pct(s.moved).padStart(7)}  old->old ${pct(s.oldToOld).padStart(7)}  (${(s.moved / ideal).toFixed(2)}x ideal)${extra}`);
  };
  run('hash mod N', modN(N), modN(N + 1));
  for (const T of [1, 16, 256]) {
    // median over 11 seeds for the ring, since token placement is random
    const movedS = [], wastedS = [];
    for (let seed = 1; seed <= 11; seed++) {
      const s = moveStats(assign(ring(oldIds, T, seed).lookup), assign(ring(newIds, T, seed).lookup), [N]);
      movedS.push(s.moved); wastedS.push(s.oldToOld);
    }
    const m = median(movedS);
    console.log(`  ${('ring, ' + T + ' token' + (T > 1 ? 's' : '') + '/node').padEnd(28)} moved ${pct(m).padStart(7)}  old->old ${pct(median(wastedS)).padStart(7)}  (${(m / ideal).toFixed(2)}x ideal; median of 11 seeds, range ${pct(Math.min(...movedS))}..${pct(Math.max(...movedS))})`);
  }
  run('jump consistent hash', jump(N), jump(N + 1));
  run('rendezvous (HRW)', rendezvous(oldIds), rendezvous(newIds));
  const t0 = slotsInitial(N);
  run('fixed 16384 slots', slotLookup(t0), slotLookup(slotsGrow(t0, N, N + 1)));
}
console.log('');

// ---------- experiment 2: balance vs tokens per node ----------
console.log('== Experiment 2: how evenly 1M keys spread over 10 nodes ==');
console.log('max/mean = keys on the fullest node / average. Ring: median over 21 seeds, and worst seed.');
const ten = range(0, 10);
for (const T of [1, 4, 16, 64, 256, 1024]) {
  const mx = [], cv = [];
  for (let seed = 1; seed <= 21; seed++) {
    const s = loadStats(assign(ring(ten, T, seed).lookup), ten);
    mx.push(s.maxOverMean); cv.push(s.cv);
  }
  console.log(`  ring T=${String(T).padEnd(5)} ring entries ${String(T * 10).padStart(6)}  max/mean median ${f3(median(mx))}  worst ${f3(Math.max(...mx))}  stddev/mean median ${f3(median(cv))}`);
}
for (const [name, lk] of [
  ['hash mod 10', modN(10)],
  ['jump consistent hash', jump(10)],
  ['rendezvous (HRW)', rendezvous(ten)],
  ['fixed 16384 slots', slotLookup(slotsInitial(10))],
]) {
  const s = loadStats(assign(lk), ten);
  console.log(`  ${name.padEnd(28)} max/mean ${f3(s.maxOverMean)}  stddev/mean ${f3(s.cv)}`);
}
console.log('');

// ---------- experiment 3: removing a node ----------
console.log('== Experiment 3: remove node 0 from 10 nodes; where do its keys go? ==');
for (const T of [1, 16, 256]) {
  const recv = [], maxAfter = [];
  for (let seed = 1; seed <= 21; seed++) {
    const b = assign(ring(ten, T, seed).lookup);
    const a = assign(ring(range(1, 10), T, seed).lookup);
    const got = new Set();
    for (let i = 0; i < KEYS; i++) if (b[i] === 0) got.add(a[i]);
    recv.push(got.size);
    maxAfter.push(loadStats(a, range(1, 10)).maxOverMean);
  }
  console.log(`  ring T=${String(T).padEnd(4)} nodes that receive node 0's keys: median ${median(recv)} of 9; fullest node after removal: max/mean median ${f3(median(maxAfter))}, worst ${f3(Math.max(...maxAfter))}`);
}
console.log('');

// ---------- experiment 4: hot keys under Zipf ----------
console.log('== Experiment 4: request share of the hottest shard, Zipf(s) popularity over 1M keys ==');
console.log('exact expected shares (no sampling): key of rank r gets r^-s / H(1M, s) of all requests.');
console.log('shards chosen by jump consistent hash; popularity rank assigned to keys in id order.');
const shardCounts = [10, 30, 100, 300, 1000];
const zipf = {};
for (const s of [0.8, 1.0, 1.2]) {
  let Hs = 0;
  const w = new Float64Array(KEYS);
  for (let r = 1; r <= KEYS; r++) { w[r - 1] = Math.pow(r, -s); Hs += w[r - 1]; }
  for (let r = 0; r < KEYS; r++) w[r] /= Hs;
  zipf[s] = [];
  console.log(`  s=${s}: hottest key alone = ${pct(w[0])} of all requests; top 10 keys = ${pct(w.slice(0, 10).reduce((a, b) => a + b, 0))}`);
  for (const S of shardCounts) {
    const lk = jump(S);
    const load = new Float64Array(S);
    for (let i = 0; i < KEYS; i++) load[lk(i)] += w[i];
    const max = Math.max(...load);
    zipf[s].push(max * S);
    console.log(`    ${String(S).padStart(4)} shards: hottest shard ${pct(max).padStart(7)} of requests = ${(max * S).toFixed(2)}x its fair share (1/${S})`);
  }
}
// mitigation: split the top-k keys into m sub-keys (key#0..key#m-1), reads fan out
console.log('  mitigation, s=1.0, 100 shards: split each of the hottest k keys into m copies (suffixes), traffic spread evenly over the copies');
{
  const s = 1.0, S = 100;
  let Hs = 0;
  const w = new Float64Array(KEYS);
  for (let r = 1; r <= KEYS; r++) { w[r - 1] = Math.pow(r, -s); Hs += w[r - 1]; }
  for (let r = 0; r < KEYS; r++) w[r] /= Hs;
  const lk = jump(S);
  for (const [k, m] of [[0, 1], [1, 10], [10, 10], [100, 10], [100, 100]]) {
    const load = new Float64Array(S);
    for (let i = 0; i < KEYS; i++) {
      if (i < k) {
        for (let c = 0; c < m; c++) {
          const sub = murmur3(`${keyName(i)}#${c}`, 3);
          load[sub % S] += w[i] / m; // sub-key placement; plain hash is fine for the spread
        }
      } else load[lk(i)] += w[i];
    }
    const max = Math.max(...load);
    console.log(`    top ${String(k).padStart(3)} keys x ${String(m).padStart(3)} copies: hottest shard ${pct(max)} = ${(max * S).toFixed(2)}x fair share`);
  }
}
console.log('');

// ---------- experiment 5: lookup cost ----------
console.log('== Experiment 5: lookup time per key (200,000 lookups, best of 5 runs) ==');
function timeIt(lookup) {
  let best = Infinity, sink = 0;
  for (let r = 0; r < 5; r++) {
    const t = process.hrtime.bigint();
    for (let i = 0; i < 200_000; i++) sink += lookup(i);
    const ns = Number(process.hrtime.bigint() - t) / 200_000;
    if (ns < best) best = ns;
  }
  if (sink === -1) console.log('');
  return best;
}
for (const N of [10, 1000]) {
  const ids = range(0, N);
  console.log(`  N=${N}: mod ${timeIt(modN(N)).toFixed(1)} ns, ring T=256 (${(N * 256).toLocaleString()} entries, binary search) ${timeIt(ring(ids, 256).lookup).toFixed(1)} ns, jump (BigInt) ${timeIt(jump(N)).toFixed(1)} ns, rendezvous ${timeIt(rendezvous(ids)).toFixed(1)} ns, slots ${timeIt(slotLookup(slotsInitial(N))).toFixed(1)} ns`);
}
console.log('(key hashes are precomputed; times are the scheme only. Jump uses BigInt here, which is far slower than the 64-bit C++ in the paper.)');
