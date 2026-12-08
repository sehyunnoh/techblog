// System Design, part 1: measure a "latency ladder" on one machine.
//
// Usage: node sd01-latency-ladder.mjs <scratch-dir>
//
// 1. Memory: pointer chasing through a random cycle (Sattolo shuffle) in
//    arrays sized to fit L1, L2, L3 and none of them. Each load depends on
//    the previous one, so the CPU cannot overlap them: ns per step is close
//    to load latency at that level.
// 2. Memory bandwidth: summing a 512 MiB Float64Array once (sequential).
// 3. Disk: append 4 KiB then fsync, 300 times, in <scratch-dir>.
// 4. Network: TCP connect time (SYN to SYN-ACK, about one round trip) to a
//    local listener and to AWS regional EC2 API endpoints. DNS is resolved
//    first so it is not counted. Median of 15 connects per host.
//
// No dependencies beyond Node itself (tested on Node 26).

import { performance } from 'node:perf_hooks';
import { openSync, writeSync, fsyncSync, closeSync, rmSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import net from 'node:net';
import dns from 'node:dns/promises';
import os from 'node:os';

const scratch = process.argv[2];
if (!scratch) {
  console.error('usage: node sd01-latency-ladder.mjs <scratch-dir>');
  process.exit(1);
}
mkdirSync(scratch, { recursive: true });

const pct = (xs, p) => {
  const s = [...xs].sort((a, b) => a - b);
  return s[Math.min(s.length - 1, Math.floor((p / 100) * s.length))];
};
const fmt = (ns) =>
  ns < 1e3 ? `${ns.toFixed(1)} ns` : ns < 1e6 ? `${(ns / 1e3).toFixed(1)} us` : `${(ns / 1e6).toFixed(2)} ms`;

console.log(`cpu: ${os.cpus()[0].model.trim()}, ${os.cpus().length} threads`);
console.log(`ram: ${(os.totalmem() / 2 ** 30).toFixed(1)} GiB, node ${process.version}, ${os.platform()}`);
console.log();

// ---- 1. pointer chasing ----------------------------------------------------
function chase(bytes, steps) {
  const n = bytes / 4;
  const next = new Uint32Array(n);
  for (let i = 0; i < n; i++) next[i] = i;
  // Sattolo's algorithm: a single cycle through every slot.
  for (let i = n - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * i);
    const t = next[i];
    next[i] = next[j];
    next[j] = t;
  }
  let p = 0;
  for (let i = 0; i < Math.min(steps, n * 2); i++) p = next[p]; // warm up
  const runs = [];
  for (let r = 0; r < 5; r++) {
    const t0 = performance.now();
    for (let i = 0; i < steps; i++) p = next[p];
    runs.push(((performance.now() - t0) * 1e6) / steps);
  }
  if (p === 0xffffffff) console.log(''); // keep p alive
  return pct(runs, 50);
}

console.log('memory load latency (pointer chase, median of 5 runs)');
const chaseSizes = [
  ['16 KiB (fits L1)', 16 * 1024],
  ['256 KiB (fits L2)', 256 * 1024],
  ['4 MiB (fits L3)', 4 * 1024 * 1024],
  ['512 MiB (main memory)', 512 * 1024 * 1024],
];
const results = {};
for (const [label, bytes] of chaseSizes) {
  const ns = chase(bytes, 20_000_000);
  results[label] = ns;
  console.log(`  ${label.padEnd(24)} ${fmt(ns)} per load`);
}

// ---- 2. sequential bandwidth ----------------------------------------------
{
  const n = (512 * 1024 * 1024) / 8;
  const a = new Float64Array(n);
  for (let i = 0; i < n; i++) a[i] = i & 7;
  const runs = [];
  let s = 0;
  for (let r = 0; r < 5; r++) {
    const t0 = performance.now();
    for (let i = 0; i < n; i++) s += a[i];
    runs.push(performance.now() - t0);
  }
  const ms = pct(runs, 50);
  const gbps = (512 / 1024) / (ms / 1000);
  console.log();
  console.log(`sequential read of 512 MiB: ${ms.toFixed(1)} ms (${gbps.toFixed(1)} GiB/s)`);
  console.log(`  so 1 MiB sequential from memory: ${fmt((ms * 1e6) / 512)}  (checksum ${s % 7})`);
}

// ---- 3. fsync --------------------------------------------------------------
{
  const file = join(scratch, 'sd01-fsync.bin');
  const fd = openSync(file, 'w');
  const buf = Buffer.alloc(4096, 1);
  const lat = [];
  for (let i = 0; i < 300; i++) {
    const t0 = performance.now();
    writeSync(fd, buf);
    fsyncSync(fd);
    lat.push((performance.now() - t0) * 1e6);
  }
  closeSync(fd);
  rmSync(file);
  console.log();
  console.log('append 4 KiB + fsync, 300 times');
  console.log(`  p50 ${fmt(pct(lat, 50))}  p90 ${fmt(pct(lat, 90))}  p99 ${fmt(pct(lat, 99))}  max ${fmt(Math.max(...lat))}`);
}

// ---- 4. TCP connect --------------------------------------------------------
function connectOnce(host, port) {
  return new Promise((resolve, reject) => {
    const t0 = performance.now();
    const s = net.connect({ host, port });
    s.setTimeout(5000);
    s.once('connect', () => {
      const ms = performance.now() - t0;
      s.destroy();
      resolve(ms);
    });
    s.once('timeout', () => {
      s.destroy();
      reject(new Error('timeout'));
    });
    s.once('error', reject);
  });
}

async function rtt(label, host, port) {
  const ip = net.isIP(host) ? host : (await dns.lookup(host, { family: 4 })).address;
  const xs = [];
  for (let i = 0; i < 15; i++) {
    try {
      xs.push(await connectOnce(ip, port));
    } catch {
      /* count only successful connects */
    }
  }
  if (xs.length === 0) {
    console.log(`  ${label.padEnd(34)} failed`);
    return;
  }
  console.log(
    `  ${label.padEnd(34)} median ${fmt(pct(xs, 50) * 1e6).padStart(9)}  min ${fmt(Math.min(...xs) * 1e6).padStart(9)}  (${xs.length}/15 ok)`,
  );
}

console.log();
console.log('TCP connect time (about one round trip), DNS excluded');
const server = net.createServer((c) => c.destroy());
await new Promise((r) => server.listen(0, '127.0.0.1', r));
await rtt('localhost (same machine)', '127.0.0.1', server.address().port);
server.close();
const regions = [
  ['us-east-1 (N. Virginia)', 'ec2.us-east-1.amazonaws.com'],
  ['us-west-2 (Oregon)', 'ec2.us-west-2.amazonaws.com'],
  ['eu-west-1 (Ireland)', 'ec2.eu-west-1.amazonaws.com'],
  ['sa-east-1 (Sao Paulo)', 'ec2.sa-east-1.amazonaws.com'],
  ['ap-northeast-2 (Seoul)', 'ec2.ap-northeast-2.amazonaws.com'],
  ['ap-southeast-2 (Sydney)', 'ec2.ap-southeast-2.amazonaws.com'],
];
for (const [label, host] of regions) await rtt(label, host, 443);
