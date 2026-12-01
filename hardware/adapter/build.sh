#!/usr/bin/env bash
# Regenerate, route, check and export the LCD adapter. Run from anywhere:
#   bash hardware/adapter/build.sh
# Needs FREEROUTING_JAR (freerouting 1.9.0 from github.com/freerouting/freerouting releases,
# kept in .toolchain/freerouting/). Its routes differ run to run; DRC below is the gate.
set -euo pipefail
cd "$(dirname "$0")"
. "${OPENRIDE_TOOLCHAIN:-$(cd ../.. && pwd)/.toolchain}/env.sh"
export KICAD_SHARE="$(dirname "$(command -v kicad-cli)")/../share/kicad"
PY="$(dirname "$(command -v kicad-cli)")/python.exe"; [ -x "$PY" ] || PY=python3  # Linux: the distribution Python has pcbnew
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT

"$PY" test_straps.py
"$PY" gen.py sch
kicad-cli sch export netlist --format kicadsexpr -o "$tmp/a.net" adapter.kicad_sch
"$PY" gen.py pcb "$tmp/a.net"
"$PY" gen.py dsn "$tmp/a.dsn"
(cd "$tmp" && java -jar "$FREEROUTING_JAR" -de a.dsn -do a.ses -mp 30 -mt 0 >fr.log 2>&1) || { cat "$tmp/fr.log"; exit 1; }
"$PY" gen.py ses "$tmp/a.ses"
"$PY" gen.py zones

mkdir -p out fab
kicad-cli sch erc --severity-all --exit-code-violations -o out/erc.rpt adapter.kicad_sch
kicad-cli pcb drc --severity-all --schematic-parity --exit-code-violations -o out/drc.rpt adapter.kicad_pcb
kicad-cli sch export pdf -o out/adapter-schematic.pdf adapter.kicad_sch
kicad-cli pcb export gerbers -o fab/gerber/ -l F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts --no-protel-ext adapter.kicad_pcb
kicad-cli pcb export drill -o fab/gerber/ --format excellon --excellon-separate-th --generate-map --map-format gerberx2 adapter.kicad_pcb
kicad-cli pcb export pos -o "$tmp/pos.csv" --format csv --units mm --side both --exclude-dnp --use-drill-file-origin adapter.kicad_pcb
kicad-cli sch export bom -o "$tmp/bom.csv" --fields 'Value,Reference,Footprint,LCSC,${DNP}' --labels 'Comment,Designator,Footprint,LCSC,DNP' --group-by 'Value,Footprint,LCSC,${DNP}' --ref-range-delimiter '' adapter.kicad_sch
"$PY" jlc.py "$tmp/bom.csv" "$tmp/pos.csv" fab
(cd fab/gerber && rm -f ../adapter-gerber.zip && "$PY" -c "import zipfile,glob;z=zipfile.ZipFile('../adapter-gerber.zip','w',zipfile.ZIP_DEFLATED);[z.write(f) for f in sorted(glob.glob('*'))]")
echo "ERC: $(tail -n 3 out/erc.rpt | tr '\n' ' ')"
echo "DRC: $(grep -E 'Found|violations' out/drc.rpt | tr '\n' ' ')"
