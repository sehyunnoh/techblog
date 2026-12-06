#!/bin/sh
# Run badkeys (https://badkeys.info, v0.0.22) over every distinct DKIM key found by
# dkim-top1000-scan.mjs. keys.json is the second output of dkim-top1000-analyze.mjs.
# Blocklist download (badkeys --update-bl) was 52 MB on 2026-12-06.
set -e
pip install badkeys==0.0.22
badkeys --update-bl -q
mkdir -p dk
node -e "const k=require('./keys.json');const fs=require('fs');const seen=new Set();
for(const x of k){if(!x.p||seen.has(x.fp))continue;seen.add(x.fp);
fs.writeFileSync('dk/'+x.fp+'.txt','v=DKIM1; k='+x.k+'; p='+x.p);}"
badkeys --dkim -j dk/*.txt > badkeys-findings.jsonl
