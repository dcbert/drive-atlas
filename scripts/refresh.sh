#!/usr/bin/env bash
# Export, check, test in the demo and take new screenshots.
# Usage: bash scripts/refresh.sh FOLDER_WITH_JSON
set -euo pipefail
source_dir=$(realpath "${1:?folder with drive-atlas-*.json}")
cd "$(dirname "$0")/.."

python3 scripts/export.py "$source_dir"
python3 scripts/test_check.py

compose=(docker compose -f demo/compose.yml)
trap '"${compose[@]}" down --volumes' EXIT
"${compose[@]}" down --volumes
"${compose[@]}" up --detach --wait grafana
node demo/screenshots.mjs --car 2 --no-images
node demo/screenshots.mjs

python3 scripts/check.py
