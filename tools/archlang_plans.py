#!/usr/bin/env python3
"""archlang_plans.py - show ArchLang plan exports at flats and properties, as symlinks and never as copies.

ArchLang (https://github.com/ChanMeng666/archlang) is the source of the plans: export the .arch file
(PDF, SVG, PNG or DXF) into a folder on this host and run this. The document files of the records then are
symlinks onto the exports, so a new export is visible at once. Run it again after an export to refresh
date and size. Existing uploads are kept, except a file with the same name and content: it becomes the link.

Usage: archlang_plans.py PLAN_DIR [--units 'flat_{no}_*.pdf'] [--property ID=FILE ...] [--title TEXT] [--dry-run]
  --units     file pattern below PLAN_DIR; {no} is the flat's number (unit.no) as digits, leading zeros allowed
  --property  attach one file (relative to PLAN_DIR) to the property with this id
Run it as a user who may write data/uploads (e.g. sudo -u www-data); the exports must be readable for the web server.
"""
import argparse
import datetime
import filecmp
import mimetypes
import os
import re
import secrets
import subprocess
import sys

DATA = os.environ.get("HV_DATA", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"))
mimetypes.add_type("image/vnd.dxf", ".dxf")


def lit(v):
    return str(v) if isinstance(v, int) else "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"


def sql(stmt):
    r = subprocess.run(["mariadb", f"--defaults-file={DATA}/my.cnf", "--default-character-set=utf8mb4", "-N", "-B"],
                       input=stmt, capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr.strip())
    return [line.split("\t") for line in r.stdout.splitlines()]


def attach(entity, rid, path, title, dry):
    """One document row of the record whose stored file is a symlink onto path."""
    name, folder = os.path.basename(path), f"{DATA}/uploads/{entity}/{rid}"
    link = same = None
    for did, stored in sql(f"SELECT id, stored_name FROM document WHERE entity={lit(entity)} AND entity_id={rid} AND filename={lit(name)} ORDER BY id DESC"):
        f = f"{folder}/{stored}"
        if os.path.islink(f) and os.readlink(f) == path:
            link = did
            break
        if same is None and os.path.isfile(f) and not os.path.islink(f) and filecmp.cmp(f, path, shallow=False):
            same = (did, f)
    what = "linked already" if link else "copy replaced by a link" if same else "link added"
    if not dry:
        st = os.stat(path)
        vals = {"title": title, "size": st.st_size, "mime": mimetypes.guess_type(path)[0] or "application/octet-stream",
                "uploaded_at": datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S")}
        if not link:
            os.makedirs(folder, mode=0o770, exist_ok=True)
            f = same[1] if same else f"{folder}/{secrets.token_hex(8)}_{re.sub(r'[^A-Za-z0-9_.-]', '_', name)}"
            os.symlink(path, f + ".new")
            os.replace(f + ".new", f)
            link = same[0] if same else None
        if link:
            sql("UPDATE document SET " + ", ".join(f"{k}={lit(v)}" for k, v in vals.items()) + f" WHERE id={link}")
        else:
            vals |= {"entity": entity, "entity_id": rid, "filename": name, "stored_name": os.path.basename(f)}
            sql(f"INSERT INTO document ({', '.join(vals)}) VALUES ({', '.join(map(lit, vals.values()))})")
    print(f"{entity} {rid}: {name}: {what}{' (dry run)' if dry else ''}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("plan_dir")
    ap.add_argument("--units", metavar="PATTERN")
    ap.add_argument("--property", action="append", default=[], metavar="ID=FILE")
    ap.add_argument("--title", default="Plan (ArchLang, aktueller Stand)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    root, jobs = os.path.abspath(a.plan_dir), []
    if a.units:
        if a.units.count("{no}") != 1:
            sys.exit("--units needs {no} once")
        rx = re.compile(re.escape(a.units).replace(r"\{no\}", r"0*(\d+)").replace(r"\*", "[^/]*") + r"\Z")
        files = {}
        for d, _, names in os.walk(root):
            for n in names:
                m = rx.match(os.path.relpath(os.path.join(d, n), root))
                if m and files.setdefault(m[1], os.path.join(d, n)) != os.path.join(d, n):
                    sys.exit(f"two files for flat {m[1]}: {files[m[1]]}, {os.path.join(d, n)}")
        units = {}
        for uid, no in sql("SELECT id, no FROM unit WHERE kind='apartment'"):
            units.setdefault(no.lstrip("0"), []).append(int(uid))
        for no, f in sorted(files.items(), key=lambda x: int(x[0])):
            if len(units.get(no, [])) != 1:
                sys.exit(f"{f}: {len(units.get(no, []))} flats with the number {no}, expected one")
            jobs.append(("unit", units[no][0], f))
    for p in a.property:
        rid, _, f = p.partition("=")
        if not rid.isdigit() or not sql(f"SELECT 1 FROM property WHERE id={int(rid)}"):
            sys.exit(f"--property {p}: no such property")
        jobs.append(("property", int(rid), os.path.join(root, f)))
    if not jobs:
        sys.exit("nothing to attach")
    for _, _, f in jobs:                                   # check everything before the first change
        if not os.path.isfile(f):
            sys.exit(f"missing: {f}")
    for e, rid, f in jobs:
        attach(e, rid, f, a.title, a.dry_run)


if __name__ == "__main__":
    main()
