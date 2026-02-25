#!/usr/bin/env bash
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

PY="python3"
command -v "$PY" >/dev/null 2>&1 || PY="python"

exec "$PY" "$HERE/install_blockbus.py" "$@"
