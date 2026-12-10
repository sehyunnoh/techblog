// sd02-request-path-budget.mjs
// System Design part 2: how each box on a request path spends the latency and
// availability budget. Three experiments, all on localhost, no dependencies.
//
//   A. Fan-out tail: a front end calls N leaf servers in parallel and waits for
//      all of them. Each leaf is asked to wait 2-5 ms, but 1 in 100 calls takes
//      100 ms. (On Windows, Node's timers round short waits up to about 15.6 ms,
//      so a normal call measures about 16 ms there; the 80 ms cut-off still
//      separates normal calls from slow ones.)
//      Measured: share of user requests slower than 80 ms, vs 1 - 0.99^N.
//   B. Hedged requests at N = 100: if a leaf call has not answered after the
//      hedge delay (40 or 60 ms, above a normal call), send a copy to a
//      second replica and take whichever answers first.
//   C. Serial chain: a request passes through D services in a row, each of which
//      fails 1 in 100 calls. Measured: success rate vs 0.99^D, with and without
//      one retry per hop.
//
// Run: node sd02-request-path-budget.mjs   (Node 18+; about two minutes)

import http from 'node:http';
import os from 'node:os';

// Seeded PRNG (mulberry32) so the injected slow calls and failures repeat.
function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const SLOW_P = 0.01; // chance that one leaf call is slow
const SLOW_MS = 100; // how slow
const FAST_MIN = 2, FAST_MAX = 5; // normal leaf time, ms
const FAIL_P = 0.01; // chance that one hop in the chain fails
const CUT_MS = 80; // a user request slower than this counts as slow

const leafRand = rng(20261210);
const failRand = rng(42);

// One HTTP server plays every leaf; the path says which "replica" is called,
// and each call draws its own delay, as an independent server would.
const leaf = http.createServer((_req, res) => {
  const slow = leafRand() < SLOW_P;
  const ms = slow ? SLOW_MS : FAST_MIN + leafRand() * (FAST_MAX - FAST_MIN);
  setTimeout(() => {
    res.writeHead(200, { 'content-type': 'text/plain' });
    res.end('ok');
  }, ms);
});

// A chain hop: fails with FAIL_P, otherwise calls the next hop (or answers).
const hop = http.createServer((req, res) => {
  const depth = Number(new URL(req.url, 'http://x').searchParams.get('left'));
  if (failRand() < FAIL_P) {
    res.writeHead(503);
    res.end('fail');
    return;
  }
  if (depth <= 1) {
    res.writeHead(200);
    res.end('ok');
    return;
  }
  call(hopPort, `/?left=${depth - 1}`, retriesPerHop).then(
    (ok) => {
      // 502 = a hop further down failed. Callers only retry 503 (this hop's
      // own failure), so a retry never re-runs the whole subtree.
      res.writeHead(ok ? 200 : 502);
      res.end(ok ? 'ok' : 'fail');
    },
  );
});

const agent = new http.Agent({ keepAlive: true, maxSockets: 1024, maxFreeSockets: 1024 });
let leafPort, hopPort;
let retriesPerHop = 0;

// Windows refuses some connects when hundreds open at once (small accept
// backlog). Such a refusal is retried and counted, never hidden.
let connectRetries = 0;
function get(port, path, attempt = 0) {
  return new Promise((resolve, reject) => {
    const req = http.get({ host: '127.0.0.1', port, path, agent }, (res) => {
      res.resume();
      res.on('end', () => resolve(res.statusCode));
    });
    req.on('error', (err) => {
      if (err.code === 'ECONNREFUSED' && attempt < 20) {
        connectRetries++;
        setTimeout(() => get(port, path, attempt + 1).then(resolve, reject), 10 * (attempt + 1));
      } else reject(err);
    });
  });
}

async function call(port, path, retries) {
  for (let i = 0; i <= retries; i++) {
    const code = await get(port, path);
    if (code === 200) return true;
    if (code !== 503) return false;
  }
  return false;
}

// Leaf call with an optional hedge: after hedgeMs, send a second copy.
function leafCall(hedgeMs, counter) {
  counter.sent++;
  const first = get(leafPort, '/a');
  if (!hedgeMs) return first;
  return new Promise((resolve) => {
    let done = false;
    const finish = (v) => {
      if (!done) {
        done = true;
        clearTimeout(t);
        resolve(v);
      }
    };
    const t = setTimeout(() => {
      counter.sent++;
      counter.hedged++;
      get(leafPort, '/b').then(finish);
    }, hedgeMs);
    first.then(finish);
  });
}

async function userRequest(n, hedgeMs, counter) {
  const t0 = process.hrtime.bigint();
  const calls = [];
  for (let i = 0; i < n; i++) calls.push(leafCall(hedgeMs, counter));
  await Promise.all(calls);
  return Number(process.hrtime.bigint() - t0) / 1e6;
}

function pct(sorted, p) {
  const i = Math.min(sorted.length - 1, Math.ceil((p / 100) * sorted.length) - 1);
  return sorted[Math.max(0, i)];
}

async function runFanout(n, requests, hedgeMs = 0) {
  const counter = { sent: 0, hedged: 0 };
  const times = [];
  // Small concurrency so the run finishes quickly without queueing in the leaf.
  const CONC = 4;
  let next = 0;
  async function worker() {
    while (next < requests) {
      next++;
      times.push(await userRequest(n, hedgeMs, counter));
    }
  }
  await Promise.all(Array.from({ length: CONC }, worker));
  times.sort((a, b) => a - b);
  const over = times.filter((t) => t > CUT_MS).length / times.length;
  return {
    n,
    requests,
    hedgeMs,
    p50: pct(times, 50),
    p95: pct(times, 95),
    p99: pct(times, 99),
    p999: pct(times, 99.9),
    overCut: over,
    predicted: 1 - Math.pow(1 - SLOW_P, n),
    extraCalls: counter.hedged / (counter.sent - counter.hedged),
  };
}

async function runChain(depth, requests, retries) {
  retriesPerHop = retries;
  let ok = 0;
  const CONC = 16;
  let next = 0;
  async function worker() {
    while (next < requests) {
      next++;
      if (await call(hopPort, `/?left=${depth}`, retries)) ok++;
    }
  }
  await Promise.all(Array.from({ length: CONC }, worker));
  const one = 1 - FAIL_P;
  const perHop = retries ? 1 - Math.pow(FAIL_P, retries + 1) : one;
  return { depth, retries, requests, success: ok / requests, predicted: Math.pow(perHop, depth) };
}

function listen(server) {
  return new Promise((r) => server.listen({ port: 0, host: '127.0.0.1', backlog: 4096 }, () => r(server.address().port)));
}

const f = (x, d = 1) => x.toFixed(d);

(async () => {
  leafPort = await listen(leaf);
  hopPort = await listen(hop);
  console.log(`node ${process.version}, ${os.cpus()[0].model}, ${os.platform()} ${os.release()}`);
  console.log(`leaf: ${FAST_MIN}-${FAST_MAX} ms normally, ${SLOW_MS} ms with p=${SLOW_P}; chain hop fails with p=${FAIL_P}`);
  console.log(`started ${new Date().toISOString()}\n`);

  // Warm up: open a pool of keep-alive sockets so later bursts reuse them.
  await Promise.all(Array.from({ length: 800 }, () => get(leafPort, '/warm')));
  await runFanout(10, 50);
  connectRetries = 0;

  console.log('A. Fan-out: user request waits for all N leaf calls');
  console.log('N    requests  p50 ms  p99 ms  p99.9 ms  >80ms measured  >80ms predicted (1-0.99^N)');
  for (const n of [1, 2, 5, 10, 20, 50, 100]) {
    const r = await runFanout(n, 2000);
    console.log(
      `${String(n).padEnd(4)} ${String(r.requests).padEnd(9)} ${f(r.p50).padStart(6)} ${f(r.p99).padStart(7)} ${f(r.p999).padStart(9)}  ${(r.overCut * 100).toFixed(1).padStart(13)}%  ${(r.predicted * 100).toFixed(1).padStart(14)}%`,
    );
  }

  console.log('\nB. Hedged requests at N = 100 (send a copy after the hedge delay)');
  console.log('hedge   p50 ms  p95 ms  p99 ms  p99.9 ms  >80ms   extra leaf calls');
  for (const h of [0, 40, 60]) {
    const r = await runFanout(100, 2000, h);
    console.log(
      `${(h ? h + ' ms' : 'none').padEnd(7)} ${f(r.p50).padStart(6)} ${f(r.p95).padStart(7)} ${f(r.p99).padStart(7)} ${f(r.p999).padStart(9)}  ${(r.overCut * 100).toFixed(1).padStart(5)}%  ${(r.extraCalls * 100).toFixed(2).padStart(6)}%`,
    );
  }

  console.log('\nC. Serial chain: D services in a row, each fails 1 in 100 calls');
  console.log('D   retries  requests  success measured  success predicted');
  for (const retries of [0, 1]) {
    for (const d of [1, 2, 4, 8, 16]) {
      const r = await runChain(d, 20000, retries);
      console.log(
        `${String(d).padEnd(3)} ${String(retries).padEnd(8)} ${String(r.requests).padEnd(9)} ${(r.success * 100).toFixed(2).padStart(15)}%  ${(r.predicted * 100).toFixed(2).padStart(16)}%`,
      );
    }
  }

  console.log(`\nrefused connects retried during the measured runs: ${connectRetries}`);
  console.log(`finished ${new Date().toISOString()}`);
  agent.destroy();
  leaf.close();
  hop.close();
})();
