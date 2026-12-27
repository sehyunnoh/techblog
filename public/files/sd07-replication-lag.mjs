// sd07-replication-lag.mjs
// System Design part 7: replication and replication lag.
//
//   Step A (measured): how long one small transaction takes to apply on this
//           machine, using SQLite in WAL mode. These timings become the
//           replica's per-transaction apply cost in every experiment below.
//   Exp 1:  steady-state lag of one replica vs how busy its single apply
//           thread is (utilization rho = write rate / apply capacity)
//   Exp 2:  catch-up after the replica pauses replay for 5 seconds
//   Exp 3:  chance that a read N ms after a write misses it (stale read)
//   Exp 4:  commit latency and acknowledged writes lost on a leader crash:
//           async vs wait-for-1 vs wait-for-2-of-3 vs wait-for-all
//   Exp 5:  read-your-writes and monotonic reads: random replica, sticky
//           replica, and waiting for the replica to reach the write's position
//
// No dependencies, no network. Node 22.5+ (uses node:sqlite).
// Run: node sd07-replication-lag.mjs
// Step A is a real measurement; everything after it is a simulation that
// replays the measured apply times. See "How I measured this" in the post.

import { DatabaseSync } from 'node:sqlite';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir, cpus } from 'node:os';
import { join } from 'node:path';
import { randomBytes } from 'node:crypto';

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
const rand = mulberry32(20261227);
const expo = (rate) => -Math.log(1 - rand()) / rate; // exponential gap, mean 1/rate
function gauss() {
  const u = 1 - rand(), v = rand();
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
}
const lognormal = (median, sigma) => median * Math.exp(sigma * gauss());
function pct(sorted, p) {
  return sorted[Math.min(sorted.length - 1, Math.floor(p * sorted.length))];
}
const f = (x, d = 2) => x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const ms = (x) => (x < 1 ? f(x, 3) : x < 100 ? f(x, 2) : f(x, 0));

console.log(`Node ${process.version}, ${cpus()[0].model.trim()}`);

// ---------- Step A: measure apply cost ----------
function measureCommits(synchronous, n) {
  const dir = mkdtempSync(join(tmpdir(), 'sd07-'));
  const db = new DatabaseSync(join(dir, 'replica.db'));
  db.exec(`PRAGMA journal_mode=WAL; PRAGMA synchronous=${synchronous};
           CREATE TABLE t(k BLOB PRIMARY KEY, v BLOB) WITHOUT ROWID;`);
  const ins = db.prepare('INSERT INTO t VALUES (?, ?)');
  db.exec('BEGIN');
  for (let i = 0; i < 200_000; i++) ins.run(randomBytes(16), randomBytes(100));
  db.exec('COMMIT');
  const out = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    const k = randomBytes(16), v = randomBytes(100);
    const t0 = process.hrtime.bigint();
    ins.run(k, v); // autocommit: one transaction per row
    out[i] = Number(process.hrtime.bigint() - t0) / 1e6; // ms
  }
  db.close();
  rmSync(dir, { recursive: true, force: true });
  return out;
}

const apply = measureCommits('NORMAL', 50_000); // replica applying a row change, no fsync
const fsyncCommit = measureCommits('FULL', 2_000); // a commit that waits for fsync
function summarize(name, arr) {
  const s = Float64Array.from(arr).sort();
  const mean = s.reduce((a, b) => a + b, 0) / s.length;
  console.log(`${name.padEnd(34)} n=${s.length}  mean ${ms(mean)} ms  p50 ${ms(pct(s, 0.5))}  p99 ${ms(pct(s, 0.99))}  p99.9 ${ms(pct(s, 0.999))}  max ${ms(s[s.length - 1])}`);
  return mean;
}
console.log('\n== A. Measured: one-row transactions in SQLite (200,000-row table, WAL mode) ==');
const applyMean = summarize('apply, synchronous=NORMAL', apply);
summarize('commit, synchronous=FULL (fsync)', fsyncCommit);
const capacity = 1000 / applyMean; // transactions per second one apply thread can sustain
console.log(`Single apply thread capacity = 1 / mean = ${f(capacity, 0)} transactions/s`);
const smooth = apply.filter((x) => x <= 1); // the same samples with the stalls (> 1 ms) removed
console.log(`Samples above 1 ms (stalls): ${apply.length - smooth.length} of ${apply.length} (${f((100 * (apply.length - smooth.length)) / apply.length, 2)}%), holding ${f((100 * (apply.reduce((a, b) => a + b, 0) - smooth.reduce((a, b) => a + b, 0))) / apply.reduce((a, b) => a + b, 0), 1)}% of all apply time`);
const sampleFsync = () => fsyncCommit[Math.floor(rand() * fsyncCommit.length)];

// ---------- the replica model ----------
// Writes commit on the leader at Poisson times. Each record travels to the
// replica over one ordered stream (TCP keeps order), then a single thread
// applies records one at a time, in order. pauses: [[start, end], ...] in ms,
// during which the apply thread does nothing (a query conflict holding replay).
// Returns commit times and apply-finish times, both in ms.
function simulateReplica({ rate, durationMs, oneWay, pauses = [], samples = apply }) {
  const cap = Math.ceil((rate / 1000) * durationMs * 1.1) + 1000;
  const commit = new Float64Array(cap), done = new Float64Array(cap);
  let t = 0, arrivePrev = 0, freeAt = 0, n = 0, p = 0;
  const perMs = rate / 1000;
  while (true) {
    t += expo(perMs);
    if (t > durationMs) break;
    const arrive = Math.max(arrivePrev, t + oneWay());
    arrivePrev = arrive;
    let start = Math.max(arrive, freeAt);
    while (p < pauses.length && pauses[p][1] <= start) p++;
    if (p < pauses.length && start >= pauses[p][0]) start = pauses[p][1];
    freeAt = start + samples[Math.floor(rand() * samples.length)];
    commit[n] = t; done[n] = freeAt; n++;
  }
  return { commit: commit.subarray(0, n), done: done.subarray(0, n), n };
}
const sameDcOneWay = () => lognormal(0.25, 0.3); // assumption: 0.5 ms round trip inside one data center
const lagsOf = (r) => {
  const lag = new Float64Array(r.n);
  for (let i = 0; i < r.n; i++) lag[i] = r.done[i] - r.commit[i];
  return lag;
};

// ---------- Exp 1: lag vs utilization ----------
console.log('\n== 1. Steady-state replica lag vs apply-thread utilization (300 s simulated per row) ==');
console.log('lag = apply finish on replica - commit on leader. M/G/1 = Pollaczek-Khinchine mean wait + mean apply + mean one-way.');
console.log('Utilization rho is always relative to the measured capacity (with stalls), so both variants get the same write rate.');
for (const [label, samples] of [['measured apply times (with stalls)', apply], ['stalls removed (samples <= 1 ms)', smooth]]) {
  const m1 = samples.reduce((a, b) => a + b, 0) / samples.length;
  const m2 = samples.reduce((a, b) => a + b * b, 0) / samples.length;
  console.log(`-- ${label}`);
  console.log('rho    writes/s   mean lag   M/G/1 mean   p50       p99       p99.9     max      (ms)');
  for (const rho of [0.3, 0.5, 0.7, 0.8, 0.9, 0.95]) {
    const rate = rho * capacity;
    const lag = lagsOf(simulateReplica({ rate, durationMs: 300_000, oneWay: sameDcOneWay, samples })).sort();
    const mean = lag.reduce((a, b) => a + b, 0) / lag.length;
    const r = (rate / 1000) * m1;
    const pk = (rate / 1000) * m2 / (2 * (1 - r)) + m1 + 0.25 * Math.exp(0.045);
    console.log(`${rho.toFixed(2)}  ${f(rate, 0).padStart(8)}   ${ms(mean).padStart(8)}   ${ms(pk).padStart(10)}   ${ms(pct(lag, 0.5)).padStart(7)}   ${ms(pct(lag, 0.99)).padStart(7)}   ${ms(pct(lag, 0.999)).padStart(7)}   ${ms(lag[lag.length - 1]).padStart(7)}`);
  }
}

// ---------- Exp 2: catch-up after a 5 s replay pause ----------
console.log('\n== 2. Catch-up after the replica pauses replay from t=10 s to t=15 s ==');
console.log('Predicted drain time after the pause = 5 s x rho / (1 - rho).');
const exp2Series = {};
for (const rho of [0.5, 0.8, 0.9, 0.95]) {
  const r = simulateReplica({ rate: rho * capacity, durationMs: 130_000, oneWay: sameDcOneWay, pauses: [[10_000, 15_000]] });
  // worst lag among writes committed in each 1-second bucket
  const worst = new Float64Array(130);
  for (let i = 0; i < r.n; i++) {
    const b = Math.floor(r.commit[i] / 1000);
    const lag = r.done[i] - r.commit[i];
    if (lag > worst[b]) worst[b] = lag;
  }
  // caught up = first write after 15 s whose lag is back under 50 ms
  let caught = null;
  for (let i = 0; i < r.n; i++) {
    if (r.commit[i] > 15_000 && r.done[i] - r.commit[i] < 50) { caught = r.done[i]; break; }
  }
  exp2Series[rho] = Array.from(worst.subarray(0, 120), (x) => +(x / 1000).toFixed(2));
  const pred = 5 * rho / (1 - rho);
  console.log(`rho ${rho.toFixed(2)}: peak lag ${f(Math.max(...worst) / 1000, 2)} s, back under 50 ms at t=${f(caught / 1000, 1)} s (${f(caught / 1000 - 15, 1)} s after replay resumed; predicted ${f(pred, 1)} s)`);
}
console.log('Worst lag (s) per 1-second bucket of commit time, every 2 s from t=0 to t=118:');
for (const rho of Object.keys(exp2Series)) {
  console.log(`rho ${rho}: ${exp2Series[rho].filter((_, i) => i % 2 === 0).join(', ')}`);
}

// ---------- Exp 3: stale-read probability vs time since the write ----------
console.log('\n== 3. Chance a read that arrives t ms after a write misses it (replica has not applied it yet) ==');
const delays = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000];
const scenarios = [
  ['same DC, rho 0.5', { rate: 0.5 * capacity, durationMs: 120_000, oneWay: sameDcOneWay }],
  ['same DC, rho 0.5, stalls removed', { rate: 0.5 * capacity, durationMs: 120_000, oneWay: sameDcOneWay, samples: smooth }],
  ['same DC, rho 0.9', { rate: 0.9 * capacity, durationMs: 120_000, oneWay: sameDcOneWay }],
  ['far region, rho 0.5', { rate: 0.5 * capacity, durationMs: 120_000, oneWay: () => lognormal(54, 0.05) }],
  ['same DC, rho 0.5, 5 s pause every 10 min', {
    rate: 0.5 * capacity, durationMs: 1_200_000, oneWay: sameDcOneWay,
    pauses: [[300_000, 305_000], [900_000, 905_000]],
  }],
];
console.log('scenario'.padEnd(42) + delays.map((d) => `${d}ms`.padStart(9)).join(''));
const exp3 = {};
for (const [name, cfg] of scenarios) {
  const r = simulateReplica(cfg);
  const counts = new Array(delays.length).fill(0);
  for (let i = 0; i < r.n; i++) {
    const lag = r.done[i] - r.commit[i];
    for (let j = 0; j < delays.length; j++) if (lag > delays[j]) counts[j]++; else break;
  }
  exp3[name] = counts.map((c) => (100 * c) / r.n);
  console.log(name.padEnd(42) + exp3[name].map((x) => `${x < 0.01 && x > 0 ? x.toExponential(1) : f(x, 2)}%`.padStart(9)).join(''));
}

// ---------- Exp 4: commit latency vs how many replicas the leader waits for ----------
console.log('\n== 4. Commit latency by acknowledgment rule (leader + replicas A, B in the same DC, C in a far region) ==');
console.log('Leader commit = measured fsync commit. A replica acks after receiving the record and fsyncing it.');
console.log('Round trips (assumed): A, B lognormal median 0.5 ms; C lognormal median 108.5 ms (part 1, home to Ireland).');
const N4 = 200_000;
const rules = { async: 0, 'wait for 1 (any)': 1, 'wait for 2 of 3': 2, 'wait for all 3': 3 };
const lat4 = Object.fromEntries(Object.keys(rules).map((k) => [k, new Float64Array(N4)]));
for (let i = 0; i < N4; i++) {
  const local = sampleFsync();
  const acks = [
    lognormal(0.5, 0.3) + sampleFsync(),
    lognormal(0.5, 0.3) + sampleFsync(),
    lognormal(108.5, 0.05) + sampleFsync(),
  ].sort((a, b) => a - b);
  for (const [k, need] of Object.entries(rules)) lat4[k][i] = local + (need === 0 ? 0 : acks[need - 1]);
}
const exp4 = {};
for (const k of Object.keys(rules)) {
  const s = lat4[k].sort();
  exp4[k] = { p50: pct(s, 0.5), p99: pct(s, 0.99) };
  console.log(`${k.padEnd(18)} p50 ${ms(pct(s, 0.5)).padStart(7)} ms   p99 ${ms(pct(s, 0.99)).padStart(7)} ms`);
}

// Acknowledged writes lost if the leader dies at a random moment, async only.
// A write is lost if the client already got "committed" but no replica had it
// durable yet. Leader commits are serialized by its fsync, so its write rate
// is limited; use 400 writes/s (80% of 1 / 2 ms).
{
  const rate = 400, durationMs = 600_000;
  const ack = [], safe = [];
  let t = 0;
  while ((t += expo(rate / 1000)) < durationMs) {
    const a = t + sampleFsync();
    const s = t + Math.min(lognormal(0.25, 0.3), lognormal(0.25, 0.3), lognormal(54, 0.05)) + sampleFsync();
    ack.push(a); safe.push(s);
  }
  let lost = 0, worst = 0;
  const crashes = 20_000;
  for (let c = 0; c < crashes; c++) {
    const crash = 1000 + rand() * (durationMs - 2000);
    let k = 0;
    // binary search the first write committed after crash - 200 ms
    let lo = 0, hi = ack.length;
    while (lo < hi) { const m = (lo + hi) >> 1; if (ack[m] < crash - 200) lo = m + 1; else hi = m; }
    for (let i = lo; i < ack.length && ack[i] - 60 < crash; i++) if (ack[i] <= crash && safe[i] > crash) k++;
    lost += k; worst = Math.max(worst, k);
  }
  console.log(`Async at ${rate} writes/s: acknowledged writes on no replica when the leader dies, mean ${f(lost / crashes, 2)}, worst of ${f(crashes, 0)} crashes ${worst}.`);
  console.log(`If the replicas are cut off for 43 s first (GitHub, 2018), the arithmetic is ${rate} x 43 = ${f(rate * 43, 0)} writes.`);
}

// ---------- Exp 5: session guarantees ----------
console.log('\n== 5. Read-your-writes and monotonic reads, two same-DC replicas at rho 0.9 ==');
{
  const rate = 0.9 * capacity;
  const reps = [0, 1].map(() => simulateReplica({ rate, durationMs: 120_000, oneWay: sameDcOneWay }));
  // how many writes replica r has applied by time t (done[] is non-decreasing)
  const appliedBy = (r, t) => {
    let lo = 0, hi = r.n;
    while (lo < hi) { const m = (lo + hi) >> 1; if (r.done[m] <= t) lo = m + 1; else hi = m; }
    return lo;
  };
  const leaderCommitsBy = (t) => {
    const c = reps[0].commit; let lo = 0, hi = c.length;
    while (lo < hi) { const m = (lo + hi) >> 1; if (c[m] <= t) lo = m + 1; else hi = m; }
    return lo;
  };
  const trials = 200_000;
  for (const gap of [1, 10, 100]) {
    let staleAny = 0; const waits = [];
    for (let i = 0; i < trials; i++) {
      const w = 1000 + Math.floor(rand() * (reps[0].n - 2000)); // my write = write #w (leader order)
      const tWrite = reps[0].commit[w];
      const r = reps[Math.floor(rand() * 2)];
      const tRead = tWrite + gap;
      if (appliedBy(r, tRead) <= w) staleAny++;
      waits.push(Math.max(0, r.done[w] - tRead)); // wait-for-position: block until write #w is applied
    }
    waits.sort((a, b) => a - b);
    const waited = waits.filter((x) => x > 0).length;
    console.log(`read ${String(gap).padStart(3)} ms after own write: random replica stale ${f((100 * staleAny) / trials, 2)}%;` +
      ` wait-for-position stale 0%, waited on ${f((100 * waited) / trials, 2)}% of reads, wait p99 ${ms(pct(waits, 0.99))} ms, p99.9 ${ms(pct(waits, 0.999))} ms, max ${ms(waits[waits.length - 1])} ms`);
  }
  for (const gap of [1, 10, 100]) {
    let backwardsRandom = 0, backwardsSticky = 0;
    for (let i = 0; i < trials; i++) {
      const t1 = 2000 + rand() * 110_000, t2 = t1 + gap;
      const a = Math.floor(rand() * 2), b = Math.floor(rand() * 2);
      if (appliedBy(reps[b], t2) < appliedBy(reps[a], t1)) backwardsRandom++;
      if (appliedBy(reps[a], t2) < appliedBy(reps[a], t1)) backwardsSticky++;
    }
    console.log(`two reads ${String(gap).padStart(3)} ms apart: second read older than first, random replica ${f((100 * backwardsRandom) / trials, 2)}%, sticky replica ${f((100 * backwardsSticky) / trials, 2)}%`);
  }
  console.log(`(Leader write rate here: ${f(rate, 0)}/s, so 1 ms of lag is about ${f(rate / 1000, 1)} writes behind; ${leaderCommitsBy(120_000).toLocaleString('en-US')} writes simulated.)`);
}
