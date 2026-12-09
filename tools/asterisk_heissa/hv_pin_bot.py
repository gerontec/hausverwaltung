#!/usr/bin/env python3
"""AGI for the hv PIN bot.
  hv_pin_bot.py fetch <caller>      ask hv.heissa.de (local on the dell) for a PIN, no audio (runs while
                                    the caller hears the ring tone); sets HVRESULT, HVUSER, HVPIN
  hv_pin_bot.py speak <user> <pin>  read username + PIN twice in German; users in the door list hear a
                                    hint first, "9" (any time, or within 5 s after the PIN) opens the door
                                    (Ebyte Modbus-TCP relay, 1 s pulse, as the Telegram door bot does)"""
import socket
import struct
import subprocess
import sys
import time

DOOR_CONF = "/etc/asterisk/hv_door.conf"   # host=, port=, unit=, users= (space separated); not in git
DOOR_LOG = "/var/log/asterisk/hv_door.log"

KEY_FILE = "/etc/asterisk/hv_call.key"
URL = "https://hv.heissa.de/call_grant.php"
HV_ADDR = "127.0.0.1"   # bot runs on the dell next to hv (heissa was too far away: US, 165 ms)
SPECIAL = {".": "dot", "-": "dash", "_": "under"}


def agi(cmd):
    sys.stdout.write(cmd + "\n")
    sys.stdout.flush()
    return sys.stdin.readline().strip()


class DoorPressed(Exception):
    pass


ESCAPE = ""   # "9" for door users: pressing it interrupts any prompt


def play(name):
    res = agi(f'STREAM FILE hvpin/{name} "{ESCAPE}"')
    if ESCAPE and "result=57" in res:   # ASCII "9"
        raise DoorPressed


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


def door_conf():
    conf = {}
    try:
        with open(DOOR_CONF) as f:
            for line in f:
                if "=" in line and not line.lstrip().startswith("#"):
                    k, v = line.split("=", 1)
                    conf[k.strip()] = v.strip()
    except OSError:
        pass
    return conf


def door_log(msg):
    try:
        with open(DOOR_LOG, "a") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


def modbus(sock, tid, unit, fc, payload):
    """one Modbus-TCP request, returns the PDU of the answer (raises on exception codes)"""
    sock.sendall(struct.pack(">HHHBB", tid, 0, len(payload) + 2, unit, fc) + payload)
    head = sock.recv(7, socket.MSG_WAITALL)
    _, _, length, _ = struct.unpack(">HHHB", head)
    pdu = sock.recv(length - 1, socket.MSG_WAITALL)
    if pdu[0] != fc:
        raise IOError(f"modbus fc {fc}: exception {pdu[1] if len(pdu) > 1 else '?'}")
    return pdu


def open_door(conf, user, caller, ip):
    """same as karla9bot.py: pulse mode 1 (0x0578), 1000 ms (0x05DC), coil 0 on; every write read back"""
    host, port, unit = conf.get("host"), int(conf.get("port", 502)), int(conf.get("unit", 1))
    try:
        with socket.create_connection((host, port), timeout=3) as s:
            s.settimeout(3)
            for tid, (reg, val) in enumerate(((0x0578, 1), (0x05DC, 1000)), 1):
                payload = struct.pack(">HH", reg, val)
                if modbus(s, tid, unit, 6, payload)[1:5] != payload:
                    raise IOError(f"write echo 0x{reg:04X} wrong")
                back = struct.unpack(">H", modbus(s, tid + 10, unit, 3, struct.pack(">HH", reg, 1))[2:4])[0]
                if back != val:
                    raise IOError(f"readback 0x{reg:04X} = {back}, want {val}")
            payload = struct.pack(">HH", 0, 0xFF00)
            if modbus(s, 3, unit, 5, payload)[1:5] != payload:
                raise IOError("coil 0 echo wrong")
            coil = modbus(s, 4, unit, 1, struct.pack(">HH", 0, 1))[2] & 1
        door_log(f"OPEN user={user} caller={caller} ip={ip} coil0_readback={coil}")
        return True
    except Exception as exc:  # noqa: BLE001
        door_log(f"FAIL user={user} caller={caller} ip={ip} {exc}")
        sys.stderr.write(f"hv_pin_bot door: {exc}\n")
        return False


def speak(user, pin, caller="", ip=""):
    global ESCAPE
    conf = door_conf()
    door = user in conf.get("users", "").split() and conf.get("host")
    try:
        play("hello")
        if door:
            ESCAPE = "9"
            play("doorhint")
        for rnd in range(2):
            if rnd:
                play("again")
            play("user")
            spell(user)                    # spelling alphabet: "Ge wie Gustav, Ha wie Heinrich"
            play("pin")
            say_pin(pin)
        play("valid")
        if not door:
            return
        if "result=57" not in agi("WAIT FOR DIGIT 5000"):
            door_log(f"NOKEY user={user} caller={caller} ip={ip}")
            return
    except DoorPressed:
        pass
    ESCAPE = ""
    play("dooropen" if open_door(conf, user, caller, ip) else "doorfail")


while sys.stdin.readline().strip():   # AGI environment
    pass
args = sys.argv[1:]
if args[:1] == ["speak"] and 3 <= len(args) <= 5:
    speak(*args[1:])
else:
    fetch(args[1] if len(args) > 1 else "")
