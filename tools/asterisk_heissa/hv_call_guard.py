#!/usr/bin/env python3
"""AGI guard in front of the hv PIN bot (first step of [dusnet-in]).
  hv_call_guard.py <callerid num> <callerid pres> <source ip>
Logs every call to LOG_FILE and sets HVGUARD:
  ok       call may go on
  anon     CLIR / no usable number -> reject at once
  blocked  a NOT whitelisted number called 3 times within 30 minutes: rejected for 30 minutes from its 3rd call
and HVCALLCOUNT = calls of this number within the last 30 minutes (this one included). Whitelisted numbers
(asked from hv, action=check, cached CHECK_CACHE s) are never blocked; the dialplan announces the count to them.
State (per number: recent call times, blocked_until) in STATE_FILE, locked with flock.
Any internal error lets the call through (logged as ERROR), so the guard never locks everybody out."""
import fcntl
import json
import os
import re
import sys
import subprocess
import time

STATE_FILE = os.environ.get("HV_GUARD_STATE", "/var/lib/asterisk/hv_call_guard.json")
LOG_FILE = os.environ.get("HV_GUARD_LOG", "/var/log/asterisk/hv_calls.log")
MAX_CALLS = 3          # the 3rd call within WINDOW still passes and starts the block
WINDOW = 30 * 60       # seconds
BLOCK = 30 * 60        # seconds, counted from the 3rd call
KEEP = 24 * 3600       # forget numbers not seen for a day
CHECK_CACHE = 300      # seconds a whitelist answer from hv is reused
KEY_FILE = "/etc/asterisk/hv_call.key"
URL = "https://hv.heissa.de/call_grant.php"
HV_ADDR = "127.0.0.1"


def agi(cmd):
    sys.stdout.write(cmd + "\n")
    sys.stdout.flush()
    return sys.stdin.readline().strip()


def log(result, num, pres, ip, extra=""):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {result:<7} num={num or '-'} pres={pres or '-'} ip={ip or '-'}{(' ' + extra) if extra else ''}\n"
    with open(LOG_FILE, "a") as f:
        f.write(line)


def is_anonymous(num, pres):
    return pres.lower().startswith("prohib") or not re.fullmatch(r"\+?[0-9]{4,20}", num)


def hv_listed(num):
    """True if hv says the number is whitelisted; errors count as not listed"""
    if os.environ.get("HV_GUARD_LISTED") is not None:   # tests
        return num in os.environ["HV_GUARD_LISTED"].split()
    with open(KEY_FILE) as f:
        key = f.read().strip()
    out = subprocess.run(
        ["curl", "-sk", "--max-time", "4", "--resolve", "hv.heissa.de:443:" + HV_ADDR,
         "-H", f"X-HV-Call-Key: {key}", "--data-urlencode", f"caller={num}", "-d", "action=check", URL],
        capture_output=True, text=True, timeout=6)
    return out.stdout.strip() == "listed"


def check(num, now):
    """returns (result, count, info) and updates the per-number state"""
    fd = os.open(STATE_FILE, os.O_RDWR | os.O_CREAT, 0o640)
    with os.fdopen(fd, "r+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            state = json.load(f)
        except ValueError:
            state = {}
        st = state.get(num, {"calls": [], "blocked_until": 0})
        st["calls"] = [t for t in st["calls"] if now - t < WINDOW] + [now]
        n = len(st["calls"])
        listed = None
        if st["blocked_until"] > now or n >= MAX_CALLS:     # only then ask hv
            lc = st.get("listed")
            if lc and now - lc[1] < CHECK_CACHE:
                listed = lc[0]
            else:
                try:
                    listed = hv_listed(num)
                except Exception:
                    listed = False
                st["listed"] = [listed, now]
        if listed:
            st["blocked_until"] = 0
            result, info = "ok", f"n={n} whitelisted"
        elif st["blocked_until"] > now:
            result, info = "blocked", f"n={n} until={time.strftime('%H:%M:%S', time.localtime(st['blocked_until']))}"
        else:
            result, info = "ok", f"n={n}"
            if n >= MAX_CALLS:
                st["blocked_until"] = now + BLOCK
                info += f" block_until={time.strftime('%H:%M:%S', time.localtime(st['blocked_until']))}"
        st["last"] = now
        state[num] = st
        state = {k: v for k, v in state.items() if now - v.get("last", 0) < KEEP}
        f.seek(0)
        f.truncate()
        json.dump(state, f)
    return result, n, info


def main():
    num, pres, ip = (sys.argv[1:] + ["", "", ""])[:3]
    # caller-controlled text: keep log lines and state keys clean
    num, pres = (re.sub(r"[^\w+@.\-]", "?", x.strip())[:40] for x in (num, pres))
    n = 0
    if is_anonymous(num, pres):
        result, info = "anon", ""
    else:
        try:
            result, n, info = check(num, time.time())
        except Exception as ex:   # never lock everybody out
            result, info = "ok", f"ERROR {type(ex).__name__}: {ex}"
    log(result.upper() if result != "ok" else "ACCEPT", num, pres, ip, info)
    agi(f'SET VARIABLE HVGUARD "{result}"')
    agi(f'SET VARIABLE HVCALLCOUNT "{n}"')


if __name__ == "__main__":
    while sys.stdin.readline().strip():   # AGI environment
        pass
    main()
