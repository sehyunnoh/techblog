// sd03-load-balancing.mjs
// System Design part 3: load balancing at L4 and L7.
//
// Part A is a discrete-event simulation (no network, seeded RNG, deterministic):
//   10 backends, each a single FIFO worker with exponential service times
//   (mean 10 ms), Poisson arrivals. Four picking rules are compared:
//   random, round robin, least outstanding requests (full scan) and
//   power of two choices (P2C: sample two at random, take the less busy).
//   A1: equal backends.  A2: one backend three times slower.
//   A3: ten independent balancers whose view of backend load is a snapshot
//       refreshed every R ms (plus the requests they sent themselves since).
//
// Part B is a real measurement on localhost: four HTTP backends, an L4 proxy
//   (copies TCP bytes, picks a backend per connection) and an L7 proxy
//   (parses HTTP, picks a backend per request), each in its own process so
//   its CPU time can be read. The client keeps 2 keep-alive connections.
//
// Usage: node sd03-load-balancing.mjs            (runs everything, ~1-2 min)
// Needs only Node (tested on Node 26). Everything stays on 127.0.0.1.

import { fork } from 'node:child_process';
import http from 'node:http';
import net from 'node:net';
import { fileURLToPath } from 'node:url';

const SELF = fileURLToPath(import.meta.url);

// ---------------------------------------------------------------- helpers
function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const expo = (rng, mean) => -Math.log(1 - rng()) * mean;
function pct(sorted, p) {
  const i = Math.min(sorted.length - 1, Math.max(0, Math.ceil((p / 100) * sorted.length) - 1));
  return sorted[i];
}
const f1 = (x) => (x >= 1000 ? Math.round(x).toLocaleString('en-US') : x.toFixed(1));

// Binary min-heap of events keyed by time.
class Heap {
  constructor() { this.a = []; }
  get size() { return this.a.length; }
  push(e) {
    const a = this.a; a.push(e); let i = a.length - 1;
    while (i > 0) { const p = (i - 1) >> 1; if (a[p].t <= a[i].t) break; [a[p], a[i]] = [a[i], a[p]]; i = p; }
  }
  pop() {
    const a = this.a; const top = a[0]; const last = a.pop();
    if (a.length) { a[0] = last; let i = 0; for (;;) { const l = 2 * i + 1, r = l + 1; let m = i;
      if (l < a.length && a[l].t < a[m].t) m = l; if (r < a.length && a[r].t < a[m].t) m = r;
      if (m === i) break; [a[m], a[i]] = [a[i], a[m]]; i = m; } }
    return top;
  }
}

// ---------------------------------------------------------------- Part A
// opts: n, serviceMeans[], load (fraction of total capacity), requests,
//       algo, balancers, refreshMs, seed
function simulate(opts) {
  const { n, serviceMeans, load, requests, algo, balancers = 1, refreshMs = 0, seed = 1 } = opts;
  const rngArr = mulberry32(seed);        // arrivals (same for every algo)
  const rngSvc = mulberry32(seed + 1000); // service times (same sequence)
  const rngPick = mulberry32(seed + 2000);
  const capacity = serviceMeans.reduce((s, m) => s + 1 / m, 0); // requests per ms
  const lambda = load * capacity;
  const outstanding = new Array(n).fill(0);
  const queue = Array.from({ length: n }, () => []);
  const busy = new Array(n).fill(false);
  const sent = new Array(n).fill(0);
  // Each balancer: its own round-robin pointer, its snapshot and own adds.
  const lbs = Array.from({ length: balancers }, () => ({
    rr: Math.floor(rngPick() * n), snap: new Array(n).fill(0), own: new Array(n).fill(0),
  }));
  const ev = new Heap();
  const lat = [];
  let t = 0, arrived = 0, nextRefresh = refreshMs > 0 ? refreshMs : Infinity;
  let maxQ = 0;
  ev.push({ t: expo(rngArr, 1 / lambda), k: 'arr' });

  const view = (lb, i) => (refreshMs > 0 ? lb.snap[i] + lb.own[i] : outstanding[i]);
  function pick(lb) {
    if (algo === 'random') return Math.floor(rngPick() * n);
    if (algo === 'round-robin') { const i = lb.rr; lb.rr = (lb.rr + 1) % n; return i; }
    if (algo === 'least-outstanding') {
      // full scan, ties broken at random
      let best = Infinity, cands = [];
      for (let i = 0; i < n; i++) { const v = view(lb, i); if (v < best) { best = v; cands = [i]; } else if (v === best) cands.push(i); }
      return cands[Math.floor(rngPick() * cands.length)];
    }
    if (algo === 'p2c') {
      const a = Math.floor(rngPick() * n); let b = Math.floor(rngPick() * (n - 1)); if (b >= a) b++;
      const va = view(lb, a), vb = view(lb, b);
      return va < vb ? a : vb < va ? b : (rngPick() < 0.5 ? a : b);
    }
    throw new Error(algo);
  }
  function start(i, now) {
    const job = queue[i].shift(); busy[i] = true;
    ev.push({ t: now + expo(rngSvc, serviceMeans[i]), k: 'done', i, arr: job });
  }
  const warm = Math.floor(requests * 0.1);
  let doneCount = 0;
  while (ev.size) {
    const e = ev.pop(); t = e.t;
    while (t >= nextRefresh) { // snapshot published to every balancer
      for (const lb of lbs) { lb.snap = outstanding.slice(); lb.own.fill(0); }
      nextRefresh += refreshMs;
    }
    if (e.k === 'arr') {
      arrived++;
      const lb = lbs[arrived % balancers];
      const i = pick(lb);
      outstanding[i]++; lb.own[i]++; sent[i]++;
      queue[i].push(t);
      if (outstanding[i] > maxQ) maxQ = outstanding[i];
      if (!busy[i]) start(i, t);
      if (arrived < requests) ev.push({ t: t + expo(rngArr, 1 / lambda), k: 'arr' });
    } else {
      const i = e.i; outstanding[i]--; busy[i] = false; doneCount++;
      if (doneCount > warm) lat.push(t - e.arr);
      if (queue[i].length) start(i, t);
    }
  }
  lat.sort((x, y) => x - y);
  const mean = lat.reduce((s, x) => s + x, 0) / lat.length;
  return { mean, p50: pct(lat, 50), p99: pct(lat, 99), maxQ, share: sent.map((s) => s / requests) };
}

const ALGOS = ['random', 'round-robin', 'least-outstanding', 'p2c'];
const N = 10, REQ = 200000;

function runA() {
  console.log('=== Part A: simulation, 10 backends, single FIFO worker each, exp service ===');
  console.log(`requests per run: ${REQ.toLocaleString('en-US')} (first 10% discarded as warm-up), 3 seeds, latencies in ms\n`);
  const avg = (rs, k) => rs.reduce((s, r) => s + r[k], 0) / rs.length;
  const seeds = [1, 2, 3];

  console.log('A1: equal backends, mean service 10 ms, load 0.9 of capacity');
  console.log('algo                 mean     p50      p99      max outstanding on one backend');
  for (const algo of ALGOS) {
    const rs = seeds.map((seed) => simulate({ n: N, serviceMeans: new Array(N).fill(10), load: 0.9, requests: REQ, algo, seed }));
    console.log(`${algo.padEnd(20)} ${f1(avg(rs, 'mean')).padStart(7)}  ${f1(avg(rs, 'p50')).padStart(7)}  ${f1(avg(rs, 'p99')).padStart(7)}  ${Math.max(...rs.map((r) => r.maxQ))}`);
  }

  // Mitzenmacher (2001), Theorem 1: limiting expected time sum_{i>=1} lambda^((d^i - d)/(d - 1)),
  // in units of the mean service time; d = 1 gives 1/(1 - lambda).
  const sm = (lam, d) => { let s = 0; for (let i = 1; i < 12; i++) s += Math.pow(lam, (Math.pow(d, i) - d) / (d - 1)); return s; };
  console.log(`theory as n -> infinity (mean): random ${f1(10 / (1 - 0.9))}, two choices ${f1(10 * sm(0.9, 2))}`);

  console.log('\nA2: backend 0 three times slower (mean 30 ms), others 10 ms, load 0.8 of total capacity');
  console.log('algo                 mean     p50      p99      share sent to slow backend');
  const slow = [30, ...new Array(N - 1).fill(10)];
  for (const algo of ALGOS) {
    const rs = seeds.map((seed) => simulate({ n: N, serviceMeans: slow, load: 0.8, requests: REQ, algo, seed }));
    console.log(`${algo.padEnd(20)} ${f1(avg(rs, 'mean')).padStart(7)}  ${f1(avg(rs, 'p50')).padStart(7)}  ${f1(avg(rs, 'p99')).padStart(7)}  ${(avg(rs.map((r) => ({ s: r.share[0] })), 's') * 100).toFixed(1)}%`);
  }
  console.log('(slow backend capacity is 1/28 of the total = 3.6%)');

  console.log('\nA3: 10 independent balancers, equal backends, load 0.9; each sees a load snapshot');
  console.log('    refreshed every R ms plus the requests it sent itself since the last snapshot');
  console.log('R(ms)  algo                 mean     p99');
  for (const R of [1, 10, 50, 100, 250, 500]) {
    for (const algo of ['least-outstanding', 'p2c']) {
      const rs = seeds.map((seed) => simulate({ n: N, serviceMeans: new Array(N).fill(10), load: 0.9, requests: REQ, algo, balancers: 10, refreshMs: R, seed }));
      console.log(`${String(R).padEnd(6)} ${algo.padEnd(20)} ${f1(avg(rs, 'mean')).padStart(7)}  ${f1(avg(rs, 'p99')).padStart(7)}`);
    }
  }
  for (const algo of ['random', 'round-robin']) {
    const rs = seeds.map((seed) => simulate({ n: N, serviceMeans: new Array(N).fill(10), load: 0.9, requests: REQ, algo, balancers: 10, seed }));
    console.log(`any    ${algo.padEnd(20)} ${f1(avg(rs, 'mean')).padStart(7)}  ${f1(avg(rs, 'p99')).padStart(7)}`);
  }
  console.log('(10 balancers, round robin: each keeps its own pointer, started at a random backend)');
}

// ---------------------------------------------------------------- Part B
const BACKEND_BASE = 47310, L4_PORT = 47320, L7_PORT = 47321, NB = 4;

function childMain(role) {
  const backends = Array.from({ length: NB }, (_, i) => BACKEND_BASE + i);
  if (role === 'backends') {
    for (let i = 0; i < NB; i++) {
      http.createServer((req, res) => { req.resume(); req.on('end', () => res.end(`b${i}`)); })
        .listen(backends[i], '127.0.0.1');
    }
  } else if (role === 'l4') {
    let rr = 0;
    net.createServer((client) => {
      const port = backends[rr]; rr = (rr + 1) % NB;
      const up = net.connect(port, '127.0.0.1');
      client.pipe(up); up.pipe(client);
      const end = () => { client.destroy(); up.destroy(); };
      client.on('error', end); up.on('error', end); client.on('close', end); up.on('close', end);
    }).listen(L4_PORT, '127.0.0.1');
  } else if (role === 'l7') {
    let rr = 0;
    const agent = new http.Agent({ keepAlive: true, maxSockets: 64 });
    http.createServer((req, res) => {
      const port = backends[rr]; rr = (rr + 1) % NB;
      const up = http.request({ host: '127.0.0.1', port, method: req.method, path: req.url, headers: req.headers, agent }, (ur) => {
        res.writeHead(ur.statusCode, ur.headers); ur.pipe(res);
      });
      up.on('error', () => { res.statusCode = 502; res.end(); });
      req.pipe(up);
    }).listen(L7_PORT, '127.0.0.1');
  }
  process.on('message', (m) => {
    if (m === 'cpu') { const u = process.cpuUsage(); process.send({ cpu: u.user + u.system }); }
    if (m === 'exit') process.exit(0);
  });
  setTimeout(() => process.send({ ready: true }), 300);
}

function spawn(role) {
  return new Promise((resolve) => {
    const c = fork(SELF, ['--child', role], { stdio: 'inherit' });
    c.once('message', () => resolve(c));
  });
}
const askCpu = (c) => new Promise((r) => { c.once('message', (m) => r(m.cpu)); c.send('cpu'); });

async function load(port, total, sockets, inflight) {
  const agent = new http.Agent({ keepAlive: true, maxSockets: sockets });
  const counts = {}; const lat = [];
  let sentN = 0;
  const t0 = performance.now();
  async function worker() {
    while (sentN < total) {
      sentN++;
      const s = performance.now();
      const body = await new Promise((resolve, reject) => {
        const r = http.get({ host: '127.0.0.1', port, path: '/', agent }, (res) => {
          let b = ''; res.setEncoding('utf8'); res.on('data', (d) => (b += d)); res.on('end', () => resolve(b));
        });
        r.on('error', reject);
      });
      lat.push(performance.now() - s);
      counts[body] = (counts[body] || 0) + 1;
    }
  }
  await Promise.all(Array.from({ length: inflight }, worker));
  const secs = (performance.now() - t0) / 1000;
  agent.destroy();
  lat.sort((a, b) => a - b);
  return { counts, rps: total / secs, p50: pct(lat, 50), p99: pct(lat, 99) };
}

async function runB() {
  console.log('\n=== Part B: real proxies on 127.0.0.1, 4 HTTP backends, client keeps 2 keep-alive connections ===');
  const be = await spawn('backends');
  const l4 = await spawn('l4');
  const l7 = await spawn('l7');
  const TOTAL = 20000, SOCKETS = 2, INFLIGHT = 8, ROUNDS = 3;
  await load(BACKEND_BASE, 2000, SOCKETS, INFLIGHT); // warm-up
  await load(L4_PORT, 2000, SOCKETS, INFLIGHT);
  await load(L7_PORT, 2000, SOCKETS, INFLIGHT);
  console.log(`${TOTAL} requests per round, ${INFLIGHT} in flight over ${SOCKETS} sockets, ${ROUNDS} rounds; proxy CPU read from the proxy process`);
  console.log('setup     req/s    p50 ms  p99 ms  proxy CPU us/req  requests per backend (b0 b1 b2 b3)');
  for (let round = 1; round <= ROUNDS; round++) {
    for (const [name, port, proc] of [['direct b0', BACKEND_BASE, null], ['L4 proxy', L4_PORT, l4], ['L7 proxy', L7_PORT, l7]]) {
      const c0 = proc ? await askCpu(proc) : 0;
      const r = await load(port, TOTAL, SOCKETS, INFLIGHT);
      const c1 = proc ? await askCpu(proc) : 0;
      const per = proc ? ((c1 - c0) / TOTAL).toFixed(1) : '-';
      const dist = [0, 1, 2, 3].map((i) => String(r.counts[`b${i}`] || 0).padStart(6)).join('');
      console.log(`${(name + ' r' + round).padEnd(12)} ${Math.round(r.rps).toString().padStart(6)}  ${r.p50.toFixed(2).padStart(6)}  ${r.p99.toFixed(2).padStart(6)}  ${per.padStart(8)}        ${dist}`);
    }
  }
  for (const c of [be, l4, l7]) c.send('exit');
}

if (process.argv[2] === '--child') {
  childMain(process.argv[3]);
} else {
  console.log(`node ${process.version}, ${new Date().toISOString()}\n`);
  const t0 = performance.now();
  runA();
  await runB();
  console.log(`\ntotal time ${((performance.now() - t0) / 1000).toFixed(0)} s`);
}
