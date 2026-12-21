#!/bin/bash
# deploy_demo.sh - public demo hvdemo.heissa.de (run on the notebook)
#   tools/deploy_demo.sh BUILD_DIR                 program files only; the data stay, also what visitors added
#   tools/deploy_demo.sh BUILD_DIR --init-data     ALSO replace the whole database and the plans: deletes everything visitors added
# --init-data: plans (neutral title block) -> data on the host of the live DB -> DB on the demo host.
# First installation: DB hvdemo, a DB user with SELECT (the rest: tools/demo_protect.sh) in /srv/hvdemo/data/my.cnf, vhost.
set -euo pipefail
mkdir -p "$1"
B=$(realpath "$1"); INIT=${2:-}; APP=$(realpath "$(dirname "$0")/..")
. "$APP/data/demo.env"   # not in git: LIVE = host of the live DB, WEB + WUSER = demo host, PLAN = folder with demo_plans.py, PLAN_ARCH
put() { rsync -a "$@" -e "ssh -l $WUSER" --rsync-path='sudo rsync' --chown=root:root --chmod=D755,F644; }
mkdir -p "$B"/app/public "$B"/app/data
rsync -a --delete "$APP/lib" "$APP/pages" "$B/app/"
cp "$APP/public/index.php" "$B/app/public/"
rsync -a --exclude swagger "$LIVE:/srv/hausverwaltung/public/assets" "$B/app/public/"
printf 'User-agent: *\nAllow: /$\nAllow: /assets/\nDisallow: /\n' > "$B/app/public/robots.txt"
printf '[app]\ndemo = 1\nbase_url = https://hvdemo.heissa.de/\n' > "$B/app/data/config.ini"
put --delete --exclude /data "$B/app/" "$WEB:/srv/hvdemo/"
put "$B/app/data/config.ini" "$WEB:/srv/hvdemo/data/"
if [ "$INIT" = --init-data ]; then
  rm -rf "$B/plans"; mkdir -p "$B/plans"
  (cd "$PLAN" && python3 demo_plans.py "$PLAN_ARCH" -o "$B/plans" >"$B/plans.log")   # exits 1 on real data in a PDF
  [ "$(ls "$B"/plans/*.pdf | wc -l)" = 22 ]
  W=$(ssh "$LIVE" mktemp -d /tmp/hvdemo.XXXXXX)
  rsync -a "$B/plans" "$APP/tools/make_demo.py" "$LIVE:$W/"
  ssh "$LIVE" "mkdir $W/out && python3 $W/make_demo.py --live /srv/hausverwaltung/data/my.cnf --out $W/out --plans $W/plans && mariadb-dump --defaults-file=/srv/hausverwaltung/data/my.cnf --no-data --skip-comments --no-tablespaces hausverwaltung > $W/out/schema.sql"
  rsync -a --delete "$LIVE:$W/out/" "$B/demo/"
  ssh "$LIVE" "rm -rf $W"
  put --delete "$B/demo/inbox" "$B/demo/uploads" "$WEB:/srv/hvdemo/data/"
  { cat "$B/demo/schema.sql" "$B/demo/demo.sql"; } | ssh -l "$WUSER" "$WEB" 'sudo mariadb hvdemo'
  ssh -l "$WUSER" "$WEB" 'bash -s' < "$APP/tools/demo_protect.sh"
fi
echo "https://hvdemo.heissa.de/ updated ${INIT}"
