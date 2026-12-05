#!/bin/sh
# Probe the SSH servers of public Git forges: which key exchange the server
# picks with a PQ-capable client (OpenSSH 10.x), which PQ KEX it offers, and
# which host key types it offers. No authentication happens; the connection
# stops at "Permission denied (publickey)".
# Usage: sh github-ssh-forge-kex.sh > github-ssh-forge-kex-output.txt
ssh -V 2>&1
date -u +"probed (UTC): %Y-%m-%dT%H:%M:%SZ"
for host in github.com gitlab.com bitbucket.org codeberg.org git.sr.ht ssh.dev.azure.com; do
  log=$(ssh -vvv -o BatchMode=yes -o StrictHostKeyChecking=no \
        -o UserKnownHostsFile=/dev/null -o ConnectTimeout=10 \
        -o IdentitiesOnly=yes -o IdentityFile=/dev/null -T git@"$host" 2>&1)
  chosen=$(printf '%s\n' "$log" | grep -m1 'kex: algorithm:' | sed 's/.*kex: algorithm: //')
  offered=$(printf '%s\n' "$log" | sed -n '/peer server KEXINIT proposal/,/host key algorithms/p' \
            | grep 'KEX algorithms:' | sed 's/.*KEX algorithms: //')
  pq=$(printf '%s\n' "$offered" | tr ',' '\n' | grep -E 'mlkem|sntrup' | paste -sd, -)
  hostkeys=$(printf '%s\n' "$log" | sed -n '/peer server KEXINIT proposal/,/ciphers ctos/p' \
            | grep 'host key algorithms:' | sed 's/.*host key algorithms: //')
  echo "== $host"
  echo "chosen kex:     ${chosen:-<none>}"
  echo "server PQ kex:  ${pq:-<none>}"
  echo "host key algos: ${hostkeys:-<none>}"
done
