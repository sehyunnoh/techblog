"""Recompute the table in google-antigravity/antigravity-cli issue #1890
("agy acp --agent <custom-agent> consumes 4x Gemini quota per token in 1.5.17
vs 1.5.16") from its raw columns only.

Inputs copied from the issue body, read 2026-11-30: native input tokens, output
tokens (thinking included), and the weekly and 5-hour quota drops in percentage
points (pp). Prices are the issue author's: $3 per 1M uncached input tokens,
$15 per 1M output tokens, zero cached tokens. Nothing here is measured by me.

Usage: python -I antigravity-quota-recalc.py > antigravity-quota-recalc-output.txt
"""
ROWS = [
    ("custom  1.5.16",    740,  2441, 0.006470, 0.025886),
    ("custom  1.5.17",    737,  3066, 0.032133, 0.128532),
    ("default 1.5.16 #1", 12007, 2868, 0.013173, 0.052696),
    ("default 1.5.16 #2", 12009, 2741, 0.012857, 0.051421),
    ("default 1.5.17 #1", 12001, 3317, 0.014293, 0.057173),
    ("default 1.5.17 #2", 12003, 3014, 0.013536, 0.054145),
]
IN_PRICE, OUT_PRICE = 3e-6, 15e-6

print(f"{'run':19}{'API $':>10}{'weekly pp':>11}{'$ / wk pp':>11}{'5h / wk':>9}{'wk pp per $':>13}")
res = {}
for name, tin, tout, wk, h5 in ROWS:
    api = tin * IN_PRICE + tout * OUT_PRICE
    res[name] = (api, wk, h5)
    print(f"{name:19}{api:10.6f}{wk:11.6f}{api / wk:11.4f}{h5 / wk:9.4f}{wk / api:13.4f}")

a, b = res["custom  1.5.16"], res["custom  1.5.17"]
print()
print(f"custom run, 1.5.17 vs 1.5.16:")
print(f"  API cost of the run     {b[0] / a[0]:.4f}x")
print(f"  raw weekly quota used   {b[1] / a[1]:.4f}x")
print(f"  raw 5-hour quota used   {b[2] / a[2]:.4f}x")
print(f"  quota per API dollar    {(b[1] / b[0]) / (a[1] / a[0]):.4f}x   <- the issue's 'relative burn'")

print()
print("Rounding sensitivity of the custom ratio if each weekly reading is off by +/- e pp:")
for e in (0.0005, 0.00005, 0.000005):
    lo = ((b[1] - e) / b[0]) / ((a[1] + e) / a[0])
    hi = ((b[1] + e) / b[0]) / ((a[1] - e) / a[0])
    print(f"  e = {e:<9} ratio between {lo:.2f} and {hi:.2f}")

d = [res[k][0] / res[k][1] for k in res if k.startswith("default")] + [a[0] / a[1]]
print()
print(f"$ per weekly pp across the 5 runs not affected by the change: "
      f"{min(d):.4f} to {max(d):.4f} (spread {(max(d) / min(d) - 1) * 100:.3f}%)")
print(f"1.5.17 custom run at the $6.00/pp rate would have used {b[0] / 6:.6f} pp; "
      f"observed {b[1]:.6f} pp = {b[1] / (b[0] / 6):.4f}x")
