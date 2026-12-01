#!/bin/sh
# Regenerate the hub protocol's nanopb code (docs/SENSOR-HUB.md §3). Same nanopb 0.4.9.3 as firmware/tools/gen_proto.sh;
# the openride/link imports resolve against the generated headers in firmware/core/proto. Safe to rerun.
set -eu
: "${NANOPB_DIR:?source .toolchain/env.sh first}"
hub="$(cd "$(dirname "$0")/.." && pwd)"
root="$(cd "$hub/../.." && pwd)"
out="$hub/common/proto"
rm -rf "$out" && mkdir -p "$out"
cd "$hub/proto"
"$NANOPB_DIR/generator-bin/nanopb_generator.exe" -q -I . -I "$root/proto" -D "$out" openride/hub/hub.proto
