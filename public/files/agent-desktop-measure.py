"""Measure agent-desktop 1.4.1 on Windows Calculator.

Usage: python measure.py <path-to-agent-desktop.exe> <pylib dir>
"""
import ctypes, json, os, platform, statistics, struct, subprocess, sys, time

BIN = sys.argv[1]
sys.path.insert(0, sys.argv[2])
import tiktoken  # noqa: E402

ENC = tiktoken.get_encoding('o200k_base')
APP = 'CalculatorApp.exe'


def run(*args):
    t = time.perf_counter()
    p = subprocess.run([BIN, *args], capture_output=True, text=True, encoding='utf-8')
    ms = (time.perf_counter() - t) * 1000
    return ms, p.stdout, json.loads(p.stdout) if p.stdout.strip().startswith('{') else None



def refs(snap):
    out = {}
    def walk(n):
        if n.get('ref_id') and n.get('name'):
            out.setdefault(n['name'], n['ref_id'])
        for c in n.get('children', []):
            walk(c)
    walk(snap['data']['tree'])
    return out


def timed(label, args, n=10):
    times, out = [], None
    run(*args)  # warm-up
    for _ in range(n):
        ms, raw, out = run(*args)
        times.append(ms)
    print(f'{label}: median {statistics.median(times):.0f} ms, min {min(times):.0f}, max {max(times):.0f} (n={n})')
    return out, raw


run("launch", "calc")
time.sleep(2)
print("agent-desktop", run("version")[2]["data"]["version"], "on Windows", platform.version())
for label, args in [
    ('snapshot -i', ['snapshot', '--app', APP, '-i']),
    ('snapshot -i --compact', ['snapshot', '--app', APP, '-i', '--compact']),
    ('snapshot (full)', ['snapshot', '--app', APP]),
]:
    out, raw = timed(label, args)
    print(f'   bytes {len(raw.encode())}, o200k tokens {len(ENC.encode(raw))}, ref_count {out["data"].get("ref_count")}')

png = os.path.abspath('calc.png')
times = []
for i in range(6):
    if os.path.exists(png):
        os.remove(png)
    ms, raw, out = run('screenshot', '--app', APP, png)
    if i:
        times.append(ms)
with open(png, 'rb') as f:
    head = f.read(24)
w, h = struct.unpack('>II', head[16:24])
print(f'screenshot: median {statistics.median(times):.0f} ms, {os.path.getsize(png)} bytes, {w}x{h} px')

# Task: 1234 x 5678 =, headless, verify by reading the display.
_, _, snap = run('snapshot', '--app', APP, '-i')
r = refs(snap)
old_seven = r['Seven']
seq = ['Clear', 'One', 'Two', 'Three', 'Four', 'Multiply by', 'Five', 'Six', 'Seven', 'Eight', 'Equals']
click_ms = []
t_task = time.perf_counter()
for name in seq:
    ms, raw, out = run('click', r[name])
    click_ms.append(ms)
    if not out or not out.get('ok'):
        print('click failed', name, raw[:400])
        break
task_ms = (time.perf_counter() - t_task) * 1000
_, _, snap2 = run('snapshot', '--app', APP, '-i')
display = [k for k in refs(snap2) if k.startswith('Display is')]
print(f'clicks: {len(click_ms)}, median {statistics.median(click_ms):.0f} ms, total {task_ms:.0f} ms')
print('display:', display, 'expected', 1234 * 5678)
print('sample click envelope:', json.dumps(out)[:600])

# Stale ref: use a ref from the first snapshot after a newer snapshot exists.
ms, raw, out = run('click', old_seven)
print('old ref after new snapshot:', raw[:500])
ms, raw, out = run('click', '@e8')
print('bare ref:', raw[:300])
run('click', refs(snap2)['Clear'])
run('close-app', APP)
