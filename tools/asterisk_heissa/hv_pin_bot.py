#!/usr/bin/env python3
"""AGI for the hv PIN bot.
  hv_pin_bot.py fetch <caller>      ask hv.heissa.de (local on the dell) for a PIN, no audio (runs while
                                    the caller hears the ring tone); sets HVRESULT, HVUSER, HVPIN
  hv_pin_bot.py speak <user> <pin>  read username + PIN twice in German"""
import os
import subprocess
import sys

KEY_FILE = "/etc/asterisk/hv_call.key"
URL = "https://hv.heissa.de/call_grant.php"
HV_ADDR = "127.0.0.1"   # bot runs on the dell next to hv (heissa was too far away: US, 165 ms)
USER_PROMPTS = "/usr/share/asterisk/sounds/hvpin/users"   # <username>.sln16, made by process_call_requests.py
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


def fetch(caller):
    result, user, pin = "error", "", ""
    try:
        with open(KEY_FILE) as f:
            key = f.read().strip()
        out = subprocess.run(
            ["curl", "-sk", "--max-time", "8", "--resolve", "hv.heissa.de:443:" + HV_ADDR,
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
    agi(f'SET VARIABLE HVUSER "{user}"')
    agi(f'SET VARIABLE HVPIN "{pin}"')


def say_pin(pin):
    """even length: pairs ("81 25" -> einundachtzig, fünfundzwanzig), otherwise digit by digit"""
    if pin.isdigit() and len(pin) % 2 == 0:
        for i in range(0, len(pin), 2):
            play(f"n{pin[i:i + 2]}")
    else:
        spell(pin)


def speak(user, pin):
    play("hello")
    for rnd in range(2):
        if rnd:
            play("again")
        if os.path.isfile(f"{USER_PROMPTS}/{user}.sln16"):
            play(f"users/{user}")      # "Ihr Benutzername lautet: <user>" as one sentence
        else:
            play("user")
            spell(user)
        play("pin")
        say_pin(pin)
    play("valid")


while sys.stdin.readline().strip():   # AGI environment
    pass
args = sys.argv[1:]
if args[:1] == ["speak"] and len(args) == 3:
    speak(args[1], args[2])
else:
    fetch(args[1] if len(args) > 1 else "")
