#!/usr/bin/env python3
"""Send one SMS through the TP-Link Archer MR600 web API (runs on kellertreppe .218, which has
192.168.9.0/24 connected). Usage: mr600_sms.py [--dry-run] <+49...>   (text on stdin)
Web password: ~/.config/mr600_web (pass: tplink/mr600-lenggries-web). --dry-run only logs in/out."""
import json
import re
import sys
from pathlib import Path

from tplinkrouterc6u import TPLinkMRClient

ROUTER = "http://192.168.9.1"


class MR600RsaJson(TPLinkMRClient):
    """MR600 v5 FW 1.7: RSA key delivered as JSON instead of JS vars (upstream PR #281)."""
    def _req_rsa_key(self):
        code, response = self._request(self._get_url(self._url_rsa_key))
        d = json.loads(response)
        assert code == 200 and d.get("ret") == 0, response
        return d["nn"], d["ee"], int(d["seq"])

    def _parse_ret_val(self, text):
        m = re.search(r'\$\.ret=(\d+);', text) or re.search(r'"ret"\s*:\s*"?(\d+)', text)
        assert m is not None, text
        return int(m.group(1))


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    args = [a for a in args if a != "--dry-run"]
    if len(args) != 1 or not re.fullmatch(r"\+[1-9]\d{6,14}", args[0]):
        sys.exit("usage: mr600_sms.py [--dry-run] <+E164>  (text on stdin)")
    text = sys.stdin.read().strip()[:300]
    pw = (Path.home() / ".config" / "mr600_web").read_text().strip()
    c = MR600RsaJson(ROUTER, pw, timeout=20)
    c.authorize()
    try:
        if dry:
            print(f"dry-run ok: would send {len(text)} chars to {args[0]}")
        else:
            c.send_sms(args[0], text)
            print(f"sent {len(text)} chars to {args[0]}")
    finally:
        c.logout()


if __name__ == "__main__":
    main()
