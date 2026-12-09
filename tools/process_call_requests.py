#!/home/gh/python/venv_py311/bin/python
"""Cron (dell, user gh, every minute): transcribe new phone access requests with faster-whisper
(CPU), guess the spoken e-mail address and mail the admin (local mailbox 'gh' on heissa) with
IP, phone number, e-mail, transcript and the recording attached."""
import configparser
import re
import subprocess
import sys
from email.message import EmailMessage
from pathlib import Path

import pymysql

BASE = Path(__file__).resolve().parent.parent
REQ_DIR = BASE / "data" / "call_requests"
MAIL_HOST = "heissa.de"     # ssh -l gh <host> /usr/sbin/sendmail -t
MAIL_TO = "gh"              # local mailbox on heissa
WORDS = [(r"\s*(?:@|\bat\b|\bät\b|\bet\b)\s*", "@"), (r"\s*\b(?:punkt|dot)\b\s*", "."),
         (r"\s*\b(?:minus|bindestrich)\b\s*", "-"), (r"\s*\bunterstrich\b\s*", "_")]


def db():
    cp = configparser.ConfigParser(strict=False, allow_no_value=True)
    cp.read(BASE / "data" / "my.cnf")
    c = cp["client"]
    return pymysql.connect(host=c.get("host", "localhost"), user=c["user"], password=c["password"].strip('"'),
                           database="hausverwaltung", charset="utf8mb4", autocommit=True)


def guess_email(text):
    t = text.lower()
    for pat, rep in WORDS:
        t = re.sub(pat, rep, t)
    t = re.sub(r"\s*([@.])\s*", r"\1", t)
    m = re.search(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", t)
    return m.group(0).strip(".") if m else None


def transcribe(path):
    from faster_whisper import WhisperModel
    m = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=2)
    segs, _ = m.transcribe(str(path), language="de", vad_filter=True,
                           initial_prompt="Name und E-Mail-Adresse, zum Beispiel max punkt mustermann at gmail punkt com")
    return " ".join(s.text.strip() for s in segs).strip()


def send(r):
    msg = EmailMessage()
    msg["Subject"] = f"hv: Zugangsanfrage per Telefon von {r['phone']}"
    msg["To"] = MAIL_TO
    msg["From"] = "hv-telefon"
    msg.set_content(
        f"Neue Zugangsanfrage am PIN-Telefon der Hausverwaltung ({r['created_at']:%d.%m.%Y %H:%M}).\n\n"
        f"Rufnummer:        {r['phone']}\n"
        f"genannte E-Mail:  {r['spoken_email'] or '(nicht erkannt, bitte Aufnahme anhören)'}\n"
        f"IP (SIP-Quelle):  {r['sip_ip'] or '-'}  (Anrufer selbst haben keine IP, das ist der Telefonanbieter)\n\n"
        f"Abschrift: {r['transcript'] or '-'}\n\n"
        f"Freigeben oder ablehnen: https://hv.heissa.de/?p=callaccess\n")
    if r["audio_file"] and (REQ_DIR / r["audio_file"]).is_file():
        msg.add_attachment((REQ_DIR / r["audio_file"]).read_bytes(), maintype="audio", subtype="wav",
                           filename=r["audio_file"])
    subprocess.run(["ssh", "-o", "BatchMode=yes", "-l", "gh", MAIL_HOST, "/usr/sbin/sendmail -t -oi"],
                   input=msg.as_bytes(), check=True, timeout=60)


def main():
    con = db()
    cur = con.cursor(pymysql.cursors.DictCursor)
    cur.execute("SELECT * FROM call_access_request WHERE mailed_at IS NULL ORDER BY id LIMIT 5")
    for r in cur.fetchall():
        if r["transcript"] is None:
            path = REQ_DIR / (r["audio_file"] or "")
            r["transcript"] = transcribe(path) if r["audio_file"] and path.is_file() else ""
            r["spoken_email"] = guess_email(r["transcript"])
            cur.execute("UPDATE call_access_request SET transcript=%s, spoken_email=%s WHERE id=%s",
                        (r["transcript"], r["spoken_email"], r["id"]))
        send(r)
        cur.execute("UPDATE call_access_request SET mailed_at=NOW() WHERE id=%s", (r["id"],))
        print(f"request {r['id']} {r['phone']} mailed", file=sys.stderr)


if __name__ == "__main__":
    main()
