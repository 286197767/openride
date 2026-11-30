#!/usr/bin/env bash
# Regenerate and check the enclosure: bash hardware/enclosure/build.sh (about half a minute).
# Fit checks first, then STEP/STL with a read-back check and the GLB with a trimesh load-back, then review renders, all into out/.
set -euo pipefail
cd "$(dirname "$0")"
. "${OPENRIDE_TOOLCHAIN:-/d/Code_Projects/openride/.toolchain}/env.sh"
export UV_PROJECT_ENVIRONMENT="$CAD_VENV" UV_CACHE_DIR="$OPENRIDE_TOOLCHAIN/cad/uv-cache"
uv sync --locked -q
uv run --locked python test_fit.py
uv run --locked python enclosure.py out
uv run --locked python render.py out
