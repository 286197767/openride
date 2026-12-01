#!/usr/bin/env bash
# Regenerate, route, check and export both screen adapters (a28, a35). Run from anywhere:
#   bash hardware/adapter/build.sh
# Needs FREEROUTING_JAR (freerouting 1.9.0 from github.com/freerouting/freerouting releases, kept in
# .toolchain/freerouting/). Its routes differ run to run; DRC (0 violations, 0 unconnected) is the gate.
set -euo pipefail
cd "$(dirname "$0")"
. "${OPENRIDE_TOOLCHAIN:-/d/Code_Projects/openride/.toolchain}/env.sh"
export KICAD_SHARE="$(dirname "$(command -v kicad-cli)")/../share/kicad"
PY="$(dirname "$(command -v kicad-cli)")/python.exe"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT

"$PY" test_adapters.py
for v in a28 a35; do
  "$PY" gen.py "$v" sch
  kicad-cli sch export netlist --format kicadsexpr -o "$tmp/$v.net" "$v/$v.kicad_sch"
  "$PY" gen.py "$v" pcb "$tmp/$v.net"
  "$PY" gen.py "$v" dsn "$tmp/$v.dsn"
  mkdir -p "$v/out" "$v/fab"
  kicad-cli sch erc --severity-all --exit-code-violations -o "$v/out/erc.rpt" "$v/$v.kicad_sch"
  for try in 1 2 3; do  # Freerouting sometimes leaves a net open; a fresh run from the unrouted board usually closes it
    (cd "$tmp" && java -jar "$FREEROUTING_JAR" -de "$v.dsn" -do "$v.ses" -mp 300 -mt 0 >"fr-$v.log" 2>&1) || { cat "$tmp/fr-$v.log"; exit 1; }
    "$PY" gen.py "$v" pcb "$tmp/$v.net"
    "$PY" gen.py "$v" ses "$tmp/$v.ses"
    "$PY" gen.py "$v" zones
    kicad-cli pcb drc --severity-all --schematic-parity --exit-code-violations -o "$v/out/drc.rpt" "$v/$v.kicad_pcb" && break
    [ "$try" = 3 ] && exit 1
  done
  kicad-cli sch export pdf -o "$v/out/$v-schematic.pdf" "$v/$v.kicad_sch"
  rm -rf "$v/fab/gerber"
  kicad-cli pcb export gerbers -o "$v/fab/gerber/" -l F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts --no-protel-ext "$v/$v.kicad_pcb"
  kicad-cli pcb export drill -o "$v/fab/gerber/" --format excellon --excellon-separate-th --generate-map --map-format gerberx2 "$v/$v.kicad_pcb"
  kicad-cli pcb export pos -o "$tmp/pos.csv" --format csv --units mm --side both --exclude-dnp --use-drill-file-origin "$v/$v.kicad_pcb"
  kicad-cli sch export bom -o "$tmp/bom.csv" --fields 'Value,Reference,Footprint,LCSC,${DNP}' --labels 'Comment,Designator,Footprint,LCSC,DNP' --group-by 'Value,Footprint,LCSC,${DNP}' --ref-range-delimiter '' "$v/$v.kicad_sch"
  "$PY" jlc.py "$tmp/bom.csv" "$tmp/pos.csv" "$v/fab" "$v"
  (cd "$v/fab/gerber" && rm -f "../$v-gerber.zip" && "$PY" -c "import zipfile,glob,sys;z=zipfile.ZipFile(sys.argv[1],'w',zipfile.ZIP_DEFLATED);[z.write(f) for f in sorted(glob.glob('*'))]" "../$v-gerber.zip")
  echo "$v ERC: $(tail -n 3 "$v/out/erc.rpt" | tr '\n' ' ')"
  echo "$v DRC: $(grep -E 'Found|violations' "$v/out/drc.rpt" | tr '\n' ' ')"
done
