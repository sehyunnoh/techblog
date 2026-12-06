// Splits sub-2048 RSA DKIM keys into vendor-wide keys (same key on 20+ domains) and per-domain keys.
// Usage: node dkim-top1000-shared-keys.mjs keys.json   (keys.json = 2nd output of dkim-top1000-analyze.mjs)
import { readFileSync } from 'node:fs';
const keys = JSON.parse(readFileSync(process.argv[2],'utf8')).filter(k=>k.cls==='rsa');
const nd={}; for(const k of keys)(nd[k.fp]??=new Set()).add(k.domain);
const shared=k=>nd[k.fp].size>=20;
const dom={}; for(const k of keys)(dom[k.domain]??=[]).push(k);
let onlyShared=0, ownWeak=0, total=0, ownAny=0, own2048all=0;
for(const [d,xs] of Object.entries(dom)){ const weak=xs.filter(x=>x.bits<2048); if(!weak.length)continue; total++; if(weak.every(shared))onlyShared++; else ownWeak++; }
for(const [d,xs] of Object.entries(dom)){ const own=xs.filter(x=>!shared(x)); if(!own.length)continue; ownAny++; if(own.every(x=>x.bits>=2048))own2048all++; }
console.log({domainsWithWeak:total,onlyViaSharedVendorKeys:onlyShared,withOwnWeakKey:ownWeak, domainsWithOwnKeys:ownAny, ownKeysAll2048plus:own2048all});
const sharedFps=Object.entries(nd).filter(([f,s])=>s.size>=20).map(([f,s])=>[f,s.size,keys.find(k=>k.fp===f).bits,keys.find(k=>k.fp===f).selector]);
console.log(sharedFps);
// unique non-shared keys bit dist
const u=new Map(); keys.filter(k=>!shared(k)).forEach(k=>u.set(k.fp,k.bits)); const b={}; [...u.values()].forEach(x=>b[x]=(b[x]||0)+1); console.log('own unique keys',u.size,b);
