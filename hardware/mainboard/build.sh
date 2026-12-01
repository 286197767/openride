#!/usr/bin/env bash
# Regenerate, place, route and check the v0.2 mainboard, then write the JLCPCB files. Run from anywhere:
# bash hardware/mainboard/build.sh. Routing is two Freerouting 1.9.0 passes (FREEROUTING_JAR, .toolchain/freerouting/):
# RF, crystals, USB and the internal buck on an empty board, then every other net around them. Freerouting routes
# differently run to run; DRC (0 violations, 0 unconnected) is the gate.
set -euo pipefail
cd "$(dirname "$0")"
. "${OPENRIDE_TOOLCHAIN:-$(cd ../.. && pwd)/.toolchain}/env.sh"
export KICAD_SHARE="$(dirname "$(command -v kicad-cli)")/../share/kicad"
PY="$(dirname "$(command -v kicad-cli)")/python.exe"; [ -x "$PY" ] || PY=python3  # Linux: the distribution Python has pcbnew
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
route() {  # dsn pass number
  "$PY" gen.py dsn "$tmp/p$1.dsn" "$1"
  (cd "$tmp" && timeout 2400 java -jar "$FREEROUTING_JAR" -de "p$1.dsn" -do "p$1.ses" -mp "${2:-20}" >"fr$1.log" 2>&1) \
    || { tail -n 30 "$tmp/fr$1.log"; exit 1; }
  "$PY" gen.py ses "$tmp/p$1.ses"
}

"$PY" test_gen.py
"$PY" gen.py sch
"$PY" gen.py fp
mkdir -p out
rm -f out/ties.json
kicad-cli sch erc --severity-all --exit-code-violations -o out/erc.rpt mainboard.kicad_sch
kicad-cli sch export netlist --format kicadsexpr -o out/mainboard.net mainboard.kicad_sch
"$PY" gen.py check out/mainboard.net
"$PY" gen.py pcb out/mainboard.net
route 1 10
"$PY" gen.py lock
"$PY" gen.py fanout
route 2 20
"$PY" gen.py lock planes
route 3 10  # pass 2 again with its routes as a start: more rip-up passes for what is left
"$PY" gen.py widen
"$PY" gen.py stitch
"$PY" gen.py zones
kicad-cli sch export pdf -o out/mainboard-schematic.pdf mainboard.kicad_sch
kicad-cli sch export bom -o out/mainboard-bom.csv --fields 'Reference,Value,Footprint,LCSC,${DNP},${QUANTITY}' \
  --labels 'Designator,Value,Footprint,LCSC,DNP,Qty' --group-by 'Value,Footprint,LCSC,${DNP}' --ref-range-delimiter '' mainboard.kicad_sch
rm -f out/drc.rpt  # a failed run must not leave the last report for drc_summary to pass
kicad-cli pcb drc --severity-all --schematic-parity -o out/drc.rpt mainboard.kicad_pcb
echo "ERC: $(tail -n 3 out/erc.rpt | tr '\n' ' ')"
"$PY" drc_summary.py out/drc.rpt
bash fab.sh
