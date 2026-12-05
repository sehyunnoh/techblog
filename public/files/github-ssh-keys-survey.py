"""Survey the SSH key types of the 1,000 most-followed GitHub users.

Method:
  1. GitHub search API: type:user, sorted by followers, 10 pages x 100
     (the search API returns at most 1,000 results).
  2. For each login, GET /users/<login>/keys (public SSH authentication keys,
     the same data as https://github.com/<login>.keys).
  3. Classify each key by its algorithm name; for ssh-rsa, decode the blob and
     read the modulus length.

Needs: Python 3.10+, an authenticated `gh` CLI on PATH.
Usage: python github-ssh-keys-survey.py OUT.json
"""
import base64, json, struct, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone


def gh(path):
    out = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if out.returncode != 0:
        return None
    return json.loads(out.stdout)


def rsa_bits(blob_b64):
    blob = base64.b64decode(blob_b64)
    parts, i = [], 0
    while i < len(blob) and len(parts) < 3:
        (n,) = struct.unpack(">I", blob[i:i + 4])
        parts.append(blob[i + 4:i + 4 + n])
        i += 4 + n
    modulus = parts[2].lstrip(b"\x00")
    return len(modulus) * 8 - (8 - modulus[0].bit_length())


def classify(key_line):
    algo, blob = key_line.split()[:2]
    if algo == "ssh-rsa":
        return f"rsa-{rsa_bits(blob)}"
    return algo


def main(out_path):
    logins = []
    for page in range(1, 11):
        res = gh(f"search/users?q=type:user+followers:%3E1000&sort=followers&order=desc&per_page=100&page={page}")
        logins += [u["login"] for u in res["items"]]
    print("users from search:", len(logins))

    def fetch(login):
        keys = gh(f"users/{login}/keys")
        if keys is None:
            return {"login": login, "error": True, "keys": []}
        return {"login": login, "error": False, "keys": [classify(k["key"]) for k in keys]}

    with ThreadPoolExecutor(8) as ex:
        users = list(ex.map(fetch, logins))
    # Publish follower rank only, not the login.
    users = [{"rank": i + 1, "error": u["error"], "keys": u["keys"]} for i, u in enumerate(users)]
    json.dump({"collected_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "users": users}, open(out_path, "w"), indent=1)
    print("errors:", sum(u["error"] for u in users))


if __name__ == "__main__":
    main(sys.argv[1])
