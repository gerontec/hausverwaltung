#!/bin/bash
# demo_protect.sh - run on the demo host right after the demo data were loaded (tools/deploy_demo.sh --init-data):
# the records present now are the protected stock. Visitors (DB user hvdemo) may insert and may change what was
# added later, plus flat 1 (unit id 1). The rule is enforced by triggers; app_setting demo_base tells the app the limits.
set -euo pipefail
DB=${DB:-hvdemo}
q() { sudo mariadb -N "$DB" -e "$1"; }
[ -z "$(q "SELECT v FROM app_setting WHERE k='demo_base'")" ] || { echo "already protected - only for freshly loaded data" >&2; exit 1; }
base=
for t in property building weg_unit unit person lease lease_rent posting cost_type expense weg_budget meter meter_reading asset \
         maintenance_plan maintenance_log ticket expected_invoice bank_rule investment; do
  n=$(q "SELECT COALESCE(MAX(id),0) FROM $t")
  extra=; [ "$t" = unit ] && extra='AND OLD.id<>1'
  sudo mariadb "$DB" <<SQL
DELIMITER //
CREATE OR REPLACE TRIGGER demo_$t BEFORE UPDATE ON $t FOR EACH ROW
  IF (OLD.id<=$n $extra) OR NEW.id<>OLD.id THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Demo: Bestand ist geschuetzt'; END IF//
DELIMITER ;
GRANT INSERT, UPDATE ON $DB.$t TO hvdemo@localhost;
SQL
  base+="${base:+,}\"$t\":$n"
done
q "GRANT INSERT ON $DB.note_log TO hvdemo@localhost; INSERT INTO app_setting (k,v) VALUES ('demo_base','{$base}')"
echo "protected: {$base}"
