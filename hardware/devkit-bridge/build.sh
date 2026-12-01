#!/usr/bin/env bash
# Regenerate, route, check and export the devkit bridge board: bash hardware/devkit-bridge/build.sh
# The generator is the screen adapters' (hardware/adapter/gen.py, variant "bridge"); routing is Freerouting as there.
# Gate: ERC 0 and DRC 0 violations, 0 unconnected.
set -euo pipefail
cd "$(dirname "$0")"
. "${OPENRIDE_TOOLCHAIN:-/d/Code_Projects/openride/.toolchain}/env.sh"
export KICAD_SHARE="$(dirname "$(command -v kicad-cli)")/../share/kicad"
PY="$(dirname "$(command -v kicad-cli)")/python.exe"
G=../adapter/gen.py v=devkit-bridge
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT

"$PY" ../adapter/test_adapters.py
"$PY" "$G" bridge sch
kicad-cli sch export netlist --format kicadsexpr -o "$tmp/$v.net" "$v.kicad_sch"
"$PY" "$G" bridge pcb "$tmp/$v.net"
"$PY" "$G" bridge dsn "$tmp/$v.dsn"
mkdir -p out fab
kicad-cli sch erc --severity-all --exit-code-violations -o out/erc.rpt "$v.kicad_sch"
for try in 1 2 3; do  # Freerouting sometimes leaves a net open; a fresh run from the unrouted board usually closes it
  (cd "$tmp" && java -jar "$FREEROUTING_JAR" -de "$v.dsn" -do "$v.ses" -mp 300 -mt 0 >fr.log 2>&1) || { cat "$tmp/fr.log"; exit 1; }
  "$PY" "$G" bridge pcb "$tmp/$v.net"
  "$PY" "$G" bridge ses "$tmp/$v.ses"
  "$PY" "$G" bridge zones
  kicad-cli pcb drc --severity-all --schematic-parity --exit-code-violations -o out/drc.rpt "$v.kicad_pcb" && break
  [ "$try" = 3 ] && exit 1
done
kicad-cli sch export pdf -o "out/$v-schematic.pdf" "$v.kicad_sch"
rm -rf fab/gerber
kicad-cli pcb export gerbers -o fab/gerber/ -l F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts --no-protel-ext "$v.kicad_pcb"
kicad-cli pcb export drill -o fab/gerber/ --format excellon --excellon-separate-th --generate-map --map-format gerberx2 "$v.kicad_pcb"
kicad-cli pcb export pos -o "$tmp/pos.csv" --format csv --units mm --side both --exclude-dnp --use-drill-file-origin "$v.kicad_pcb"
kicad-cli sch export bom -o "$tmp/bom.csv" --fields 'Value,Reference,Footprint,LCSC,${DNP}' --labels 'Comment,Designator,Footprint,LCSC,DNP' --group-by 'Value,Footprint,LCSC,${DNP}' --ref-range-delimiter '' "$v.kicad_sch"
"$PY" ../adapter/jlc.py "$tmp/bom.csv" "$tmp/pos.csv" fab "$v"
(cd fab/gerber && rm -f "../$v-gerber.zip" && "$PY" -c "import zipfile,glob,sys;z=zipfile.ZipFile(sys.argv[1],'w',zipfile.ZIP_DEFLATED);[z.write(f) for f in sorted(glob.glob('*'))]" "../$v-gerber.zip")
echo "$v ERC: $(tail -n 3 out/erc.rpt | tr '\n' ' ')"
echo "$v DRC: $(grep -E 'Found|violations' out/drc.rpt | tr '\n' ' ')"
