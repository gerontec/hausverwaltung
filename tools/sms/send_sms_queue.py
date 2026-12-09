#!/usr/bin/env python3
"""Send queued SMS (data/sms_out/*.json, written by lib/call_login.php when [call] sms_pin = 1)
through the MR600 on kellertreppe (ssh pi@192.168.178.218 ~/bin/mr600_sms.py).
Started by hv-sms.path (systemd, user gh) as soon as a file appears."""
import json
import subprocess
import sys
import time
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent.parent / "data"
QUEUE, FAILED = DATA / "sms_out", DATA / "sms_failed"   # failed jobs leave the queue (path unit would loop)
HOST = "pi@192.168.178.218"

for f in sorted(QUEUE.glob("*.json")):
    try:
        job = json.loads(f.read_text())
        if time.time() - f.stat().st_mtime > 600:      # a PIN SMS older than its validity is useless
            print(f"{f.name}: expired, dropped", file=sys.stderr)
        else:
            r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", HOST,
                                "python3 ~/bin/mr600_sms.py " + job["to"]],
                               input=job["text"], capture_output=True, text=True, timeout=90)
            print(f"{f.name}: {r.stdout.strip() or r.stderr.strip()[-200:]}", file=sys.stderr)
            if r.returncode != 0:
                raise RuntimeError(f"ssh/mr600 exit {r.returncode}")
        f.unlink()
    except Exception as exc:  # noqa: BLE001
        print(f"{f.name}: {exc} -> sms_failed/", file=sys.stderr)
        FAILED.mkdir(exist_ok=True)
        f.rename(FAILED / f.name)
