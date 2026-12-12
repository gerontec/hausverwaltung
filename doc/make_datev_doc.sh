#!/bin/bash
# Renders Hausverwaltung_Datev.pdf: page 1 workflow diagram, page 2 German explanation,
# page 3 anonymised ERiC check protocol (Graphviz + pdfunite), all pages A4 portrait (fit_a4.py)
set -euo pipefail
cd "$(dirname "$0")"
dot -Tpdf Hausverwaltung_Datev_workflow.dot -o /tmp/hv_datev_p1.pdf
dot -Tpdf Hausverwaltung_Datev_text.dot -o /tmp/hv_datev_p2.pdf
dot -Tpdf Hausverwaltung_Datev_pruefung.dot -o /tmp/hv_datev_p3.pdf
pdfunite /tmp/hv_datev_p1.pdf /tmp/hv_datev_p2.pdf /tmp/hv_datev_p3.pdf /tmp/hv_datev_all.pdf
python3 fit_a4.py /tmp/hv_datev_all.pdf Hausverwaltung_Datev.pdf   # every page A4 portrait
rm -f /tmp/hv_datev_p1.pdf /tmp/hv_datev_p2.pdf /tmp/hv_datev_p3.pdf /tmp/hv_datev_all.pdf
# the taxsoma repo carries a copy (GitHub cannot follow a symlink into another repo)
if [ -d "${TAXSOMA_DIR:-$HOME/taxsoma}/doc" ]; then
    cp Hausverwaltung_Datev.pdf "${TAXSOMA_DIR:-$HOME/taxsoma}/doc/" && echo "copied to ${TAXSOMA_DIR:-$HOME/taxsoma}/doc/ - commit it there too"
fi
echo Hausverwaltung_Datev.pdf
