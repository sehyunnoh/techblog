#!/bin/sh
# Bytes on the wire for one TLS 1.3 handshake, hybrid offer vs classical offer.
# Numbers come from openssl s_client's own "handshake has read/written" line.
openssl version
date -u +"run at %Y-%m-%d %H:%M UTC"
for h in google.com cloudflare.com; do
  for g in '*X25519MLKEM768:*X25519' '*X25519'; do
    printf '%s offer=%s -> ' "$h" "$g"
    echo | openssl s_client -connect "$h:443" -servername "$h" -groups "$g" 2>&1 |
      grep -o 'Negotiated TLS1.3 group: [^ ]*\|Peer Temp Key: [^,]*\|handshake has read [0-9]* bytes and written [0-9]* bytes' | tr '\n' ' '
    echo
  done
done
