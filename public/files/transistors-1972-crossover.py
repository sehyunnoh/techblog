"""Recompute the 'a 5090 has more transistors than existed on Earth in 1972' claim.

Model and anchors are copied from the page's own source code
(https://piyh.github.io/cumulative-transistors-vs-personal-devices/, ANNUAL_ANCHORS and
buildGlobalSeries). Everything below is plain log-linear interpolation of ANNUAL output
between anchors, summed into a running total. The sensitivity runs are ours.
"""
import math

ANCHORS = [(1947, 1.0), (1954, 1.3e6), (2002, 1.0e18), (2014, 1.32e21), (2018, 3.70e21), (2026, 1.0e22)]
GB202 = 92.2e9  # RTX 5090 die, per Wikipedia 'Transistor count' (cites TechPowerUp)


def series(anchors, bow=0.0):
    """Yearly output and running total. bow bends the 1954-2002 leg: log10 shift of
    bow*sin(pi*t) at fractional position t (0 at both anchors, so the endpoints stay put)."""
    ann, cum, total = {}, {}, 0.0
    for y in range(1947, 2027):
        for (ya, na), (yb, nb) in zip(anchors, anchors[1:]):
            if ya <= y <= yb:
                t = (y - ya) / (yb - ya)
                lg = math.log10(na) + t * (math.log10(nb) - math.log10(na))
                if (ya, yb) == (1954, 2002):
                    lg += bow * math.sin(math.pi * t)
                ann[y] = 10 ** lg
                break
        total += ann[y]
        cum[y] = total
    return ann, cum


def crossover(cum, target):
    """Fractional year where the running total passes target (log-linear between years),
    same inversion the page uses."""
    ys = sorted(cum)
    for a, b in zip(ys, ys[1:]):
        if cum[a] <= target <= cum[b]:
            return a + (math.log10(target) - math.log10(cum[a])) / (math.log10(cum[b]) - math.log10(cum[a]))
    return None


def with_anchor(year, factor):
    return [(y, n * factor if y == year else n) for y, n in ANCHORS]


ann, cum = series(ANCHORS)
print("== 1. Does the model reproduce the cumulative totals it was anchored to? ==")
print(f"cumulative to 2014: {cum[2014]:.3e}   (Handy 2014 estimate: 2.913e21)")
print(f"cumulative to 2018: {cum[2018]:.3e}   (Laws estimate: 1.3e22)")
print()
print("== 2. The headline number ==")
for y in (1970, 1971, 1972, 1973):
    print(f"cumulative through {y}: {cum[y]:.3e}   ({cum[y]/GB202:.2f} x one RTX 5090 die)")
print(f"crossover year for {GB202:.3e} transistors: {crossover(cum, GB202):.2f}")
print(f"growth rate of annual output, 1954-2002: x{(1e18/1.3e6)**(1/48):.3f}/yr, doubling every {math.log(2)/math.log((1e18/1.3e6)**(1/48)):.2f} yr")
print()
print("== 3. Sensitivity: the page's own stated uncertainty (+-0.3 OOM on an anchor, i.e. x0.5 / x2) ==")
for yr in (1954, 2002):
    for f in (0.5, 1, 2):
        _, c = series(with_anchor(yr, f))
        print(f"anchor {yr} x{f:<3}: crossover {crossover(c, GB202):.2f}, cum(1972) {c[1972]:.3e}")
print()
print("== 4. Sensitivity: shape of the 1954-2002 leg (bow in orders of magnitude at mid-leg) ==")
for b in (-1.0, -0.5, -0.25, 0, 0.25, 0.5, 1.0):
    _, c = series(ANCHORS, bow=b)
    print(f"bow {b:+.2f} OOM: crossover {crossover(c, GB202):.2f}, cum(1972) {c[1972]:.3e}, cum(2002) {c[2002]:.3e}")
print()
print("== 5. Same bow, but re-checking cumulative-to-2014 against Handy (a bow must not break the anchors) ==")
for b in (-1.0, -0.5, 0, 0.5, 1.0):
    _, c = series(ANCHORS, bow=b)
    print(f"bow {b:+.2f}: cum(2014) {c[2014]:.3e} (target 2.913e21)")
