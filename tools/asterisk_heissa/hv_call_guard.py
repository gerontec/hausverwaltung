#!/usr/bin/env python3
"""AGI guard in front of the hv PIN bot (first step of [dusnet-in]).
  hv_call_guard.py <callerid num> <callerid pres> <source ip>
Logs every call to LOG_FILE and sets HVGUARD:
  ok       call may go on
  anon     CLIR / no usable number -> reject at once
  blocked  the number called 3 times within 30 minutes: rejected for 30 minutes from its 3rd call
State (per number: recent call times, blocked_until) in STATE_FILE, locked with flock.
Any internal error lets the call through (logged as ERROR), so the guard never locks everybody out."""
import fcntl
import json
import os
import re
import sys
import time

STATE_FILE = os.environ.get("HV_GUARD_STATE", "/var/lib/asterisk/hv_call_guard.json")
LOG_FILE = os.environ.get("HV_GUARD_LOG", "/var/log/asterisk/hv_calls.log")
MAX_CALLS = 3          # the 3rd call within WINDOW still passes and starts the block
WINDOW = 30 * 60       # seconds
BLOCK = 30 * 60        # seconds, counted from the 3rd call
KEEP = 24 * 3600       # forget numbers not seen for a day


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


def check(num, now):
    """returns (result, info) and updates the per-number state"""
    fd = os.open(STATE_FILE, os.O_RDWR | os.O_CREAT, 0o640)
    with os.fdopen(fd, "r+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            state = json.load(f)
        except ValueError:
            state = {}
        st = state.get(num, {"calls": [], "blocked_until": 0})
        if st["blocked_until"] > now:
            result, info = "blocked", f"until={time.strftime('%H:%M:%S', time.localtime(st['blocked_until']))}"
        else:
            st["calls"] = [t for t in st["calls"] if now - t < WINDOW] + [now]
            n = len(st["calls"])
            result, info = "ok", f"n={n}"
            if n >= MAX_CALLS:
                st["blocked_until"] = now + BLOCK
                st["calls"] = []
                info += f" block_until={time.strftime('%H:%M:%S', time.localtime(st['blocked_until']))}"
        st["last"] = now
        state[num] = st
        state = {k: v for k, v in state.items() if now - v.get("last", 0) < KEEP}
        f.seek(0)
        f.truncate()
        json.dump(state, f)
    return result, info


def main():
    num, pres, ip = (sys.argv[1:] + ["", "", ""])[:3]
    # caller-controlled text: keep log lines and state keys clean
    num, pres = (re.sub(r"[^\w+@.\-]", "?", x.strip())[:40] for x in (num, pres))
    if is_anonymous(num, pres):
        result, info = "anon", ""
    else:
        try:
            result, info = check(num, time.time())
        except Exception as ex:   # never lock everybody out
            result, info = "ok", f"ERROR {type(ex).__name__}: {ex}"
    log(result.upper() if result != "ok" else "ACCEPT", num, pres, ip, info)
    agi(f'SET VARIABLE HVGUARD "{result}"')


if __name__ == "__main__":
    while sys.stdin.readline().strip():   # AGI environment
        pass
    main()
