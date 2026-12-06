"""Count AI models above the compute thresholds used by AI rules, from Epoch AI's data.

Data: Epoch AI, "Data on AI Models" (CC BY), https://epoch.ai/data/ai-models
  large_scale_ai_models.csv  (models trained with > 1e23 FLOP)
  frontier_ai_models.csv     (Epoch's own definition: top 5 by training compute at release)
  all_ai_models.csv          (every model Epoch tracks)
Usage: python frontier-vs-foundation-epoch-counts.py <dir-with-the-three-csvs>
Training compute is Epoch's estimate; many values are marked 'Speculative' or 'Likely'.
"""
import csv, sys, os, collections

d = sys.argv[1]
def load(name):
    with open(os.path.join(d, name), encoding='utf-8') as f:
        return list(csv.DictReader(f))

def flop(r):
    try: return float(r['Training compute (FLOP)'])
    except (ValueError, KeyError): return None

ls = load('large_scale_ai_models.csv')
fr = load('frontier_ai_models.csv')
print(f'large_scale rows: {len(ls)}, with compute value: {sum(1 for r in ls if flop(r))}')
print(f'frontier (Epoch top-5) rows: {len(fr)}')
print('latest publication date in large_scale:', max(r['Publication date'] for r in ls if r['Publication date']))

for thr, label in [(1e23, '>1e23'), (1e25, '>1e25 (EU AI Act systemic-risk presumption)'), (1e26, '>1e26 (CA SB 53 frontier model; EO 14110 reporting)')]:
    rows = [r for r in ls if (flop(r) or 0) > thr]
    years = collections.Counter(r['Publication date'][:4] for r in rows)
    print(f'\n{label}: {len(rows)} models')
    print('  by year:', dict(sorted(years.items())))
    if thr >= 1e25:
        acc = collections.Counter((r['Model accessibility'] or '(blank)') for r in rows)
        print('  accessibility:', dict(acc.most_common()))
        orgs = collections.Counter()
        for r in rows:
            for o in (r['Organization'] or '(blank)').split(','):
                orgs[o.strip()] += 1
        print('  organizations:', dict(orgs.most_common(15)))
        ctry = collections.Counter()
        for r in rows:
            for c in (r['Country (of organization)'] or '(blank)').split(','):
                ctry[c.strip()] += 1
        print('  countries:', dict(ctry.most_common(8)))
        conf = collections.Counter(r['Confidence'] or '(blank)' for r in rows)
        print('  compute confidence:', dict(conf.most_common()))

print('\nAll models > 1e26 FLOP, newest first:')
for r in sorted((r for r in ls if (flop(r) or 0) > 1e26), key=lambda r: r['Publication date'], reverse=True):
    print(f"  {r['Publication date']}  {flop(r):.2e}  {r['Model'][:40]:40}  {r['Organization'][:30]:30}  {r['Model accessibility'][:30]:30}  {r['Confidence']}")

print('\nEpoch frontier (top-5 at release) models published 2026:')
for r in sorted((r for r in fr if r['Publication date'].startswith('2026')), key=lambda r: r['Publication date']):
    c = flop(r)
    print(f"  {r['Publication date']}  {c:.2e}  {r['Model'][:40]:40}  {r['Organization'][:30]:30}  {r['Model accessibility'][:30]}" if c else f"  {r['Publication date']}  n/a  {r['Model']}")

print('\nAll models > 1e25 FLOP, newest first:')
for r in sorted((r for r in ls if (flop(r) or 0) > 1e25), key=lambda r: r['Publication date'], reverse=True):
    print(f"  {r['Publication date']}  {flop(r):.2e}  {r['Model'][:40]:40}  {r['Organization'][:30]:30}  {r['Model accessibility'][:30]:30}  {r['Confidence']}")

print('\nEpoch frontier (top-5 at release) models published 2024-2025:')
for r in sorted((r for r in fr if r['Publication date'][:4] in ('2024', '2025')), key=lambda r: r['Publication date']):
    c = flop(r)
    print(f"  {r['Publication date']}  {(f'{c:.2e}' if c else 'n/a'):8}  {r['Model'][:40]:40}  {r['Organization'][:30]}")

print('\nlarge_scale rows from 2025-2026 with NO compute estimate, by organization (compute undisclosed):')
miss = [r for r in ls if not flop(r) and r['Publication date'][:4] in ('2025', '2026')]
print(' ', len(miss), 'rows;', dict(collections.Counter(r['Organization'].split(',')[0].strip() for r in miss).most_common(12)))
for org in ('Google DeepMind', 'Anthropic', 'OpenAI', 'DeepSeek'):
    names = [r['Model'] for r in miss if org.lower() in r['Organization'].lower()]
    print(f'  {org}: {len(names)}', '; '.join(names[:8]))

print('\nlarge_scale models published 2025-2026, by domain (first listed) and accessibility:')
recent = [r for r in ls if r['Publication date'][:4] in ('2025', '2026')]
print('  total rows:', len(recent))
print('  domain:', dict(collections.Counter(r['Domain'].split(',')[0].strip() for r in recent).most_common(10)))
def acc_group(a):
    a = a or ''
    if a.startswith('Open weights'): return 'open weights'
    if a in ('API access', 'Hosted access (no API)'): return 'API or hosted only'
    if a == 'Unreleased': return 'unreleased'
    return '(blank/other)'
print('  accessibility:', dict(collections.Counter(acc_group(r['Model accessibility']) for r in recent).most_common()))
for dom in ('Language', 'Multimodal', 'Image generation', 'Video', 'Speech', 'Biology', 'Robotics', 'Vision'):
    xs = [r for r in recent if r['Domain'].split(',')[0].strip() == dom]
    print(f'  {dom}: {len(xs)} e.g.', '; '.join(f"{r['Model']} ({r['Organization'].split(',')[0]})" for r in sorted(xs, key=lambda r: r['Publication date'], reverse=True)[:6]))

print('\nall_ai_models: models published in 2026, how many have a training-compute estimate, by organization:')
al = load('all_ai_models.csv')
print('  latest publication date in all_ai_models:', max(r['Publication date'] for r in al if r['Publication date']))
for org in ('Anthropic', 'OpenAI', 'Google DeepMind', 'xAI', 'Meta', 'DeepSeek', 'Moonshot', 'Mistral AI', 'Alibaba'):
    xs = [r for r in al if org.lower() in r['Organization'].lower() and r['Publication date'] >= '2026-01']
    est = [r for r in xs if flop(r)]
    acc = collections.Counter(acc_group(r['Model accessibility']) for r in xs)
    print(f'  {org:16} 2026 models={len(xs):3}  with compute estimate={len(est):3}  {dict(acc)}')
    print('     newest:', '; '.join(f"{r['Model']} ({r['Publication date']})" for r in sorted(xs, key=lambda r: r['Publication date'], reverse=True)[:4]))
