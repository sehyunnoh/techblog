"""
Recompute the arithmetic behind Requesty's "Claude's 5-minute timer is 23% of your
coding bill" post (Dec 1 2026), using Anthropic's published list prices, and ask one
extra question: when does the 1-hour cache option (2x write) beat the 5-minute default?

Prices are $/million tokens from platform.claude.com/docs/en/about-claude/pricing
(read 2 Dec 2026). Only input-side cache cost is modelled. Output tokens are ignored.
Run: python prompt-cache-pause-breakeven.py
"""
import math, random

PRICES = {  # input, 5m write, 1h write, cache read
    "Opus 5.5":   dict(inp=4.0, w5=5.0,  w1=8.0, rd=0.20),
    "Sonnet 5.5": dict(inp=2.0, w5=2.5,  w1=4.0, rd=0.10),
}

def usd(tokens, per_mtok):
    return tokens / 1e6 * per_mtok

print("== 1. Check the headline arithmetic ==")
for m, p in PRICES.items():
    print(f"{m}: write/input={p['w5']/p['inp']:.2f}x  1h write/input={p['w1']/p['inp']:.2f}x  read/input={p['rd']/p['inp']:.2f}x  write/read={p['w5']/p['rd']:.0f}x")
p = PRICES["Opus 5.5"]
for n in (207_000, 210_000):
    r, w = usd(n, p["rd"]), usd(n, p["w5"])
    print(f"Opus 5.5, {n:,} token prefix: warm read ${r:.3f}, rebuild at 5m write ${w:.3f}, extra ${w-r:.3f}")
print(f"Requesty's expected cost per 5-30 min pause: 0.81 x $1.06 = ${0.81*1.06:.2f} (they report $0.86)")
ps = PRICES["Sonnet 5.5"]
print(f"Sonnet 5.5, 140,000 token prefix: write ${usd(140_000, ps['w5']):.2f} (they report $0.35 median loss per miss)")

# ---- 2. Session model ----
P0, F, T = 20_000, 207_000, 60   # first prefix, final prefix (their median miss prompt), turns
delta = (F - P0) / (T - 1)

def session_cost(prices, write_key, pauses_5to60, pauses_over60):
    """Cost of cache writes+reads for one session.
    pauses_5to60: turn indices after which the user paused 5-60 minutes.
    pauses_over60: turn indices after which the user paused over an hour."""
    ttl_minutes = 5 if write_key == "w5" else 60
    w = prices[write_key]; rd = prices["rd"]
    cost = usd(P0, w)  # turn 0 writes the whole first prompt
    prefix = P0
    for t in range(1, T):
        miss = (t in pauses_over60) or (t in pauses_5to60 and ttl_minutes == 5)
        if miss:
            cost += usd(prefix, w)      # rebuild the whole old prefix
        else:
            cost += usd(prefix, rd)     # warm read
        cost += usd(delta, w)           # new tokens always written
        prefix += delta
    return cost

def evenly(k):
    return {round(T * (j + 1) / (k + 1)) for j in range(k)}

print("\n== 2. One 60-turn session, prefix grows 20k -> 207k tokens, Opus 5.5 ==")
print("k = pauses of 5-60 min per session, none longer than an hour")
print(f"{'k':>3} {'5m TTL $':>9} {'1h TTL $':>9} {'1h saves':>9}")
rows = []
for k in range(0, 9):
    a = session_cost(PRICES["Opus 5.5"], "w5", evenly(k), set())
    b = session_cost(PRICES["Opus 5.5"], "w1", evenly(k), set())
    rows.append((k, a, b))
    print(f"{k:>3} {a:>9.2f} {b:>9.2f} {a-b:>+9.2f}")

# continuous break-even in k via linear interpolation
for (k0, a0, b0), (k1, a1, b1) in zip(rows, rows[1:]):
    d0, d1 = a0 - b0, a1 - b1
    if d0 < 0 <= d1:
        print(f"break-even k (5m == 1h): {k0 + (-d0)/(d1-d0):.2f} pauses per session")

print("\n== 3. Same, but some pauses run past an hour (both TTLs miss; 1h write costs more) ==")
print("Pauses placed at random turns, 20000 trials per cell, mean saving of 1h over 5m, Opus 5.5 ($/session)")
random.seed(7)
print(f"{'k total':>8} " + " ".join(f"{'over60='+str(int(f*100))+'%':>11}" for f in (0, 0.25, 0.5, 0.75)))
be = {}
for k in (1, 2, 3, 4, 6, 8):
    cells = []
    for f in (0, 0.25, 0.5, 0.75):
        tot = 0.0
        for _ in range(20000):
            turns = random.sample(range(1, T), k)
            n_long = round(k * f)
            long_set, short_set = set(turns[:n_long]), set(turns[n_long:])
            tot += session_cost(PRICES["Opus 5.5"], "w5", short_set, long_set) - session_cost(PRICES["Opus 5.5"], "w1", short_set, long_set)
        cells.append(tot / 20000)
    print(f"{k:>8} " + " ".join(f"{c:>+11.2f}" for c in cells))

print("\n== 4. Requesty's pauses-per-session table through the break-even ==")
for label, k in (("15-60 min session", 1.1), ("1-4 h session", 3.3), ("4-24 h session", 5.9), ("over 24 h session", 13.9)):
    # interpolate savings between integer k with all pauses under 1 hour (best case for 1h)
    lo, hi = int(math.floor(k)), int(math.ceil(k))
    def sv(kk):
        return session_cost(PRICES["Opus 5.5"], "w5", evenly(kk), set()) - session_cost(PRICES["Opus 5.5"], "w1", evenly(kk), set())
    s = sv(lo) if lo == hi else sv(lo) + (sv(hi) - sv(lo)) * (k - lo)
    print(f"{label:<20} k={k:>4}: 1h saves ${s:+.2f} per 60-turn session if every pause is under an hour")

print("\n== 5. Keep-alive ping arithmetic (not tested against the API) ==")
P = 207_000
rebuild = usd(P, PRICES["Opus 5.5"]["w5"])
ping = usd(P, PRICES["Opus 5.5"]["rd"])
print(f"rebuild at 5m write: ${rebuild:.3f}; one warm-read ping: ${ping:.3f}; pings to equal one rebuild: {rebuild/ping:.0f}")
print(f"at one ping per 4.5 min that is {rebuild/ping*4.5:.0f} minutes of pause before rebuilding is cheaper")
