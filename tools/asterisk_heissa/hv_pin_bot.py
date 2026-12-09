#!/usr/bin/env python3
"""AGI: ask hv.heissa.de (dell via VPN) for a login PIN for the caller and read
username + PIN to him in German. Sets HVRESULT = ok | notlisted | badnumber | error."""
import subprocess
import sys

KEY_FILE = "/etc/asterisk/hv_call.key"
URL = "https://hv.heissa.de/call_grant.php"
SPECIAL = {".": "dot", "-": "dash", "_": "under"}


def agi(cmd):
    sys.stdout.write(cmd + "\n")
    sys.stdout.flush()
    return sys.stdin.readline().strip()


def play(name):
    agi(f'STREAM FILE hvpin/{name} ""')


def spell(text):
    for ch in text.lower():
        if ch.isdigit():
            play(f"d{ch}")
        elif "a" <= ch <= "z":
            play(f"l{ch}")
        elif ch in SPECIAL:
            play(SPECIAL[ch])


while sys.stdin.readline().strip():   # AGI environment
    pass

caller = sys.argv[1] if len(sys.argv) > 1 else ""
result, user, pin = "error", "", ""
try:
    with open(KEY_FILE) as f:
        key = f.read().strip()
    out = subprocess.run(
        ["curl", "-sk", "--max-time", "8", "--resolve", "hv.heissa.de:443:10.8.0.23",
         "-H", f"X-HV-Call-Key: {key}", "--data-urlencode", f"caller={caller}", URL],
        capture_output=True, text=True, timeout=10)
    parts = out.stdout.strip().split()
    if parts and parts[0] == "ok" and len(parts) == 3:
        result, user, pin = parts
    elif parts and parts[0].isalpha():
        result = parts[0]
except Exception as exc:  # noqa: BLE001 - AGI must never crash the call
    sys.stderr.write(f"hv_pin_bot: {exc}\n")

agi(f'SET VARIABLE HVRESULT "{result}"')
if result == "ok":
    play("hello")
    for rnd in range(2):
        if rnd:
            play("again")
        play("user")
        spell(user)
        play("pin")
        spell(pin)
    play("valid")
