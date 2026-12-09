#!/bin/bash
# Renders Hausverwaltung_Datev.pdf: page 1 workflow diagram, page 2 German explanation (Graphviz + pdfunite)
set -euo pipefail
cd "$(dirname "$0")"
dot -Tpdf Hausverwaltung_Datev_workflow.dot -o /tmp/hv_datev_p1.pdf
dot -Tpdf Hausverwaltung_Datev_text.dot -o /tmp/hv_datev_p2.pdf
pdfunite /tmp/hv_datev_p1.pdf /tmp/hv_datev_p2.pdf Hausverwaltung_Datev.pdf
rm -f /tmp/hv_datev_p1.pdf /tmp/hv_datev_p2.pdf
echo Hausverwaltung_Datev.pdf
