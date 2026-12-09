#!/bin/bash
# Upload the spoken access request of a non-whitelisted caller to hv (local on the dell), then delete it.
# Called from the dialplan h extension: hv_access_upload.sh <caller> <sip_ip> <file>
CALLER=$1; FILE=$3
# remote_addr is "[v6]:port" or "v4:port" -> bare address
SIPIP=$(printf "%s" "$2" | sed -E "s/^\[([0-9a-fA-F:.]+)\]:[0-9]+$/\1/; s/^([0-9.]+):[0-9]+$/\1/" | tr -cd "0-9a-fA-F:.")
[ -s "$FILE" ] || FILE=""
for i in 1 2 3; do
  R=$(curl -sk --max-time 30 --resolve hv.heissa.de:443:127.0.0.1 -H "X-HV-Call-Key: $(cat /etc/asterisk/hv_call.key)" \
      --form-string action=request --form-string "caller=$CALLER" --form-string "sip_ip=$SIPIP" \
      ${FILE:+-F "audio=@$FILE;type=audio/wav"} https://hv.heissa.de/call_grant.php)
  logger -t hv_access_upload "caller=$CALLER result=$R"
  case "$R" in stored|ratelimit) [ -n "$FILE" ] && rm -f "$FILE"; exit 0;; esac
  sleep 20
done
