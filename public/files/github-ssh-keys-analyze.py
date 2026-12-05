"""Summarize github-ssh-keys-raw.json (from github-ssh-keys-survey.py).

Usage: python github-ssh-keys-analyze.py github-ssh-keys-raw.json
"""
import json, sys
from collections import Counter

data = json.load(open(sys.argv[1]))
users = data["users"]
print("collected (UTC):", data["collected_utc"])
print("users surveyed:", len(users))

with_keys = [u for u in users if u["keys"]]
print("users with >=1 public SSH key:", len(with_keys))
all_keys = [k for u in users for k in u["keys"]]
print("total keys:", len(all_keys))


def family(k):
    if k.startswith("rsa-"):
        return "RSA"
    return {
        "ssh-ed25519": "Ed25519",
        "sk-ssh-ed25519@openssh.com": "Ed25519 (security key)",
        "ecdsa-sha2-nistp256": "ECDSA P-256",
        "sk-ecdsa-sha2-nistp256@openssh.com": "ECDSA P-256 (security key)",
        "ecdsa-sha2-nistp384": "ECDSA P-384",
        "ecdsa-sha2-nistp521": "ECDSA P-521",
    }.get(k, k)


print("\n== keys by type ==")
for t, n in Counter(family(k) for k in all_keys).most_common():
    print(f"{t:30s} {n:5d}  {100*n/len(all_keys):5.1f}%")

print("\n== RSA keys by modulus size ==")
for t, n in sorted(Counter(k for k in all_keys if k.startswith("rsa-")).items(),
                   key=lambda x: int(x[0][4:])):
    print(f"{t:12s} {n:5d}")

# Per-user view. Bauer and Larson suggest P-384 or RSA >= 3072 as the
# classical keys to move to; "only Ed25519/P-256" users have nothing else on file.
def kinds(u):
    return {family(k) for k in u["keys"]}

def has_p256(u):
    return any("P-256" in family(k) for k in u["keys"])

def has_strong_classical(u):
    return any(k in ("ecdsa-sha2-nistp384", "ecdsa-sha2-nistp521") or
               (k.startswith("rsa-") and int(k[4:]) >= 3072) for k in u["keys"])

def only_256bit_curves(u):
    return all(family(k) in ("Ed25519", "Ed25519 (security key)",
                             "ECDSA P-256", "ECDSA P-256 (security key)") for k in u["keys"])

print("\n== per user (users with keys) ==")
n = len(with_keys)
rows = [
    ("has an Ed25519 key", sum("Ed25519" in kinds(u) or "Ed25519 (security key)" in kinds(u) for u in with_keys)),
    ("has a P-256 key", sum(has_p256(u) for u in with_keys)),
    ("has any RSA key", sum("RSA" in kinds(u) for u in with_keys)),
    ("has an RSA key < 3072 bits", sum(any(k.startswith("rsa-") and int(k[4:]) < 3072 for k in u["keys"]) for u in with_keys)),
    ("has P-384/P-521 or RSA >= 3072", sum(has_strong_classical(u) for u in with_keys)),
    ("has P-384 or P-521", sum(any(k in ("ecdsa-sha2-nistp384", "ecdsa-sha2-nistp521") for k in u["keys"]) for u in with_keys)),
    ("only 256-bit curve keys (Ed25519/P-256)", sum(only_256bit_curves(u) for u in with_keys)),
    ("has a security-key (sk-) key", sum(any(k.startswith("sk-") for k in u["keys"]) for u in with_keys)),
    ("has RSA only", sum(kinds(u) == {"RSA"} for u in with_keys)),
]
for label, c in rows:
    print(f"{label:42s} {c:4d}  {100*c/n:5.1f}%")

print("\n== keys per user (users with keys) ==")
for k, c in sorted(Counter(len(u["keys"]) for u in with_keys).items()):
    print(f"{k:3d} keys: {c}")

print("\n== by follower rank band (users with keys / only-256-bit-curve users) ==")
for lo in range(0, 1000, 250):
    band = [u for u in users[lo:lo + 250] if u["keys"]]
    print(f"ranks {lo+1:4d}-{lo+250:4d}: {len(band):3d} with keys, "
          f"{sum(only_256bit_curves(u) for u in band):3d} only Ed25519/P-256, "
          f"{sum('RSA' in kinds(u) for u in band):3d} have RSA")
