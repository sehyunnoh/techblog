"""Open-weight vs closed-weight models: who makes them and how far behind they are.

Data (Epoch AI, CC BY), downloaded 2026-12-06:
  https://epoch.ai/data/benchmark_data.zip -> epoch_capabilities_index/eci_scores.csv,
      gpqa_diamond.csv, swe_bench_verified.csv, frontiermath_tiers_1_3_v2.csv, model_metadata.csv
  https://epoch.ai/data/all_ai_models.csv
Usage: python open-weight-gap-epoch.py <benchmark_data_dir> <all_ai_models.csv>
"""
import csv, sys, os, collections, datetime as dt

bdir, allcsv = sys.argv[1], sys.argv[2]
def rd(p): return list(csv.DictReader(open(p, encoding='utf-8')))
D = lambda s: dt.date.fromisoformat(s[:10])

eci = [r for r in rd(os.path.join(bdir, 'epoch_capabilities_index', 'eci_scores.csv')) if r['date']]
for r in eci: r['e'] = float(r['eci']); r['d'] = D(r['date'])
op = sorted([r for r in eci if r['Accessibility group'] == 'Open weights'], key=lambda r: r['d'])
cl = sorted([r for r in eci if r['Accessibility group'] == 'Closed weights'], key=lambda r: r['d'])
print(f'ECI rows: {len(eci)}  open: {len(op)}  closed: {len(cl)}  latest date: {max(r["d"] for r in eci)}')

def best_by(rows, day):
    xs = [r for r in rows if r['d'] <= day]
    return max(xs, key=lambda r: r['e']) if xs else None

def first_reach(rows, score):
    xs = [r for r in rows if r['e'] >= score]
    return min(xs, key=lambda r: r['d']) if xs else None

print('\nQuarter-end snapshot: best closed vs best open ECI, gap in points, and time lag')
print('(lag = how long before the best open model, a closed model first reached its score)')
for y in range(2023, 2027):
    for m in (3, 6, 9, 12):
        day = dt.date(y, m, 28) if not (y == 2026 and m == 12) else dt.date(2026, 12, 6)
        bc, bo = best_by(cl, day), best_by(op, day)
        if not bc or not bo: continue
        fr = first_reach(cl, bo['e'])
        lag = (bo['d'] - fr['d']).days / 30.44 if fr and fr['d'] <= bo['d'] else 0.0
        # months behind *as of the snapshot*: since closed first reached the open best
        behind = (day - fr['d']).days / 30.44 if fr else 0.0
        print(f"  {day}  closed {bc['e']:6.1f} ({bc['Model'][:22]:22})  open {bo['e']:6.1f} ({bo['Model'][:24]:24})  gap {bc['e']-bo['e']:5.1f}  "
              f"closed first reached open-best on {fr['d'] if fr else '-'} ({fr['Model'][:20] if fr else '-'}), behind {behind:4.1f} mo")

print('\nBest open model per country (ECI):')
bc = collections.defaultdict(list)
for r in op: bc[r['Country (of organization)']].append(r)
for c, xs in sorted(bc.items(), key=lambda kv: -max(r['e'] for r in kv[1])):
    b = max(xs, key=lambda r: r['e'])
    orgs = collections.Counter(r['Organization'] for r in xs)
    print(f"  {c:26} n={len(xs):3}  best {b['e']:6.1f} {b['Model']} ({b['Organization']}, {b['date']})  orgs: {dict(orgs.most_common(6))}")

print('\nBest open model per organization (ECI, top 20):')
bo = {}
for r in op:
    if r['Organization'] not in bo or r['e'] > bo[r['Organization']]['e']: bo[r['Organization']] = r
for r in sorted(bo.values(), key=lambda r: -r['e'])[:20]:
    print(f"  {r['e']:6.1f}  {r['Organization'][:28]:28} {r['Country (of organization)'][:24]:24} {r['Model']} ({r['date']}, {r['Model accessibility']})")

print('\nTop closed per organization (ECI):')
bco = {}
for r in cl:
    if r['Organization'] not in bco or r['e'] > bco[r['Organization']]['e']: bco[r['Organization']] = r
for r in sorted(bco.values(), key=lambda r: -r['e'])[:8]:
    print(f"  {r['e']:6.1f}  {r['Organization'][:28]:28} {r['Model']} ({r['date']})")

# Epoch-run benchmarks
al = rd(allcsv)
acc = {}
for r in al: acc[r['Model'].strip().lower()] = r['Model accessibility']
def bench(fname, label):
    rows = rd(os.path.join(bdir, fname))
    print(f'\n{label} ({fname}): {len(rows)} rows')
    print('  columns:', list(rows[0].keys())[:8])
    return rows
meta = {}
for r in rd(os.path.join(bdir, 'model_metadata.csv')):
    if r['model_version']: meta[r['model_version']] = r
def grp(a):
    a = a or ''
    return 'open' if a.startswith('Open weights') else 'closed' if a in ('API access', 'Hosted access (no API)') else 'other'
for fname, label in (('gpqa_diamond.csv', 'GPQA Diamond (Epoch-run)'), ('swe_bench_verified.csv', 'SWE-bench Verified (Epoch-run)'),
                     ('frontiermath_tiers_1_3_v2.csv', 'FrontierMath Tiers 1-3 v2 (Epoch-run)')):
    rows = bench(fname, label)
    scored = []
    for r in rows:
        m = meta.get(r['Model version'])
        if not m: continue
        sc = r.get('Best score (across scorers)') or r.get('mean_score')
        if not sc: continue
        scored.append((float(sc), r['Model version'], grp(m['accessibility']), r.get('Country', ''), r.get('Release date', ''), m['display_name']))
    print(f'  rows with accessibility from model_metadata.csv: {len(scored)}')
    for g in ('closed', 'open'):
        xs = sorted([x for x in scored if x[2] == g], reverse=True)[:5]
        print(f'  top {g}:', '; '.join(f'{x[5] or x[1]} {x[0]*100:.1f}% ({x[3][:13]}, {x[4]})' for x in xs))

print('\nall_ai_models: open-weight models published 2025-01-01 or later, by country and organization')
ow = [r for r in al if (r['Model accessibility'] or '').startswith('Open weights') and r['Publication date'] >= '2025-01-01']
print('  total', len(ow))
cc = collections.defaultdict(collections.Counter)
for r in ow:
    c = (r['Country (of organization)'] or '(blank)').split(',')[0].strip()
    cc[c][r['Organization'].split(',')[0].strip()] += 1
for c, orgs in sorted(cc.items(), key=lambda kv: -sum(kv[1].values()))[:16]:
    print(f"  {c:28} {sum(orgs.values()):4}  {dict(orgs.most_common(7))}")
for c in ('Korea (Republic of)', 'South Korea', 'Japan', 'India', 'Switzerland', 'United Arab Emirates', 'Canada', 'United Kingdom', 'Germany'):
    xs = [r for r in ow if c.lower() in (r['Country (of organization)'] or '').lower()]
    if xs:
        xs.sort(key=lambda r: r['Publication date'], reverse=True)
        print(f'  [{c}] newest:', '; '.join(f"{r['Model']} ({r['Organization'].split(',')[0]}, {r['Publication date']})" for r in xs[:6]))

print('\nLicense type of open-weight models published since 2025-01-01 (all_ai_models):')
print(' ', dict(collections.Counter(r['Model accessibility'] for r in ow).most_common()))

print('\nTop 10 open-weight models by ECI, with parameter count from all_ai_models:')
pm = {r['Model'].strip(): r for r in al}
for r in sorted(op, key=lambda r: -r['e'])[:10]:
    a = pm.get(r['Model'].strip())
    p = a['Parameters'] if a and a['Parameters'] else ''
    print(f"  {r['e']:6.1f}  {r['Model'][:30]:30} {r['Organization'][:16]:16} params={float(p)/1e9:,.0f}B" if p else f"  {r['e']:6.1f}  {r['Model'][:30]:30} {r['Organization'][:16]:16} params=n/a")
