#!/usr/bin/env bash
# Regenerate, route the key nets and check the v0.2 mainboard. Run from anywhere: bash hardware/mainboard/build.sh
# Only gen.py ROUTE nets are routed (power, RF, USB, plane vias); DRC allows the remaining ratsnest and fails on
# anything else. Freerouting 1.9.0 (FREEROUTING_JAR, .toolchain/freerouting/) routes differently run to run.
set -euo pipefail
cd "$(dirname "$0")"
. "${OPENRIDE_TOOLCHAIN:-/d/Code_Projects/openride/.toolchain}/env.sh"
export KICAD_SHARE="$(dirname "$(command -v kicad-cli)")/../share/kicad"
PY="$(dirname "$(command -v kicad-cli)")/python.exe"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT

"$PY" test_gen.py
"$PY" gen.py sch
"$PY" gen.py fp
mkdir -p out
kicad-cli sch erc --severity-all --exit-code-violations -o out/erc.rpt mainboard.kicad_sch
kicad-cli sch export netlist --format kicadsexpr -o out/mainboard.net mainboard.kicad_sch
"$PY" gen.py check out/mainboard.net
"$PY" gen.py pcb out/mainboard.net
"$PY" gen.py dsn "$tmp/m.dsn"
(cd "$tmp" && timeout 1200 java -jar "$FREEROUTING_JAR" -de m.dsn -do m.ses -mp 20 -mt 0 >fr.log 2>&1) || { cat "$tmp/fr.log"; exit 1; }
"$PY" gen.py ses "$tmp/m.ses"
"$PY" gen.py fanout
"$PY" gen.py zones
kicad-cli sch export pdf -o out/mainboard-schematic.pdf mainboard.kicad_sch
kicad-cli sch export bom -o out/mainboard-bom.csv --fields 'Reference,Value,Footprint,LCSC,${DNP},${QUANTITY}' \
  --labels 'Designator,Value,Footprint,LCSC,DNP,Qty' --group-by 'Value,Footprint,LCSC,${DNP}' --ref-range-delimiter '' mainboard.kicad_sch
rm -f out/drc.rpt  # a failed run must not leave the last report for drc_summary to pass
kicad-cli pcb drc --severity-all --schematic-parity -o out/drc.rpt mainboard.kicad_pcb
echo "ERC: $(tail -n 3 out/erc.rpt | tr '\n' ' ')"
"$PY" drc_summary.py out/drc.rpt
