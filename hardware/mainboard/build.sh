#!/usr/bin/env bash
# Regenerate and check the v0.1 mainboard. Run from anywhere: bash hardware/mainboard/build.sh
# Placement only: no tracks yet, so DRC reports unconnected items (counted, not a failure).
set -euo pipefail
cd "$(dirname "$0")"
. "${OPENRIDE_TOOLCHAIN:-/d/Code_Projects/openride/.toolchain}/env.sh"
export KICAD_SHARE="$(dirname "$(command -v kicad-cli)")/../share/kicad"
PY="$(dirname "$(command -v kicad-cli)")/python.exe"

"$PY" test_gen.py
"$PY" gen.py sch
"$PY" gen.py fp
mkdir -p out
kicad-cli sch erc --severity-all --exit-code-violations -o out/erc.rpt mainboard.kicad_sch
kicad-cli sch export netlist --format kicadsexpr -o out/mainboard.net mainboard.kicad_sch
"$PY" gen.py check out/mainboard.net
"$PY" gen.py pcb out/mainboard.net
"$PY" gen.py zones
kicad-cli sch export pdf -o out/mainboard-schematic.pdf mainboard.kicad_sch
kicad-cli sch export bom -o out/mainboard-bom.csv --fields 'Reference,Value,Footprint,LCSC,${DNP},${QUANTITY}' \
  --labels 'Designator,Value,Footprint,LCSC,DNP,Qty' --group-by 'Value,Footprint,LCSC,${DNP}' --ref-range-delimiter '' mainboard.kicad_sch
kicad-cli pcb drc --severity-all --schematic-parity -o out/drc.rpt mainboard.kicad_pcb || true
echo "ERC: $(tail -n 3 out/erc.rpt | tr '\n' ' ')"
"$PY" drc_summary.py out/drc.rpt
