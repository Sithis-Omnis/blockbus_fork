#!/usr/bin/env bash
set -euo pipefail

# BlockBus local installer (Linux)
# - Installs BlockBus for the current user (no sudo) from:
#   - the current directory (default), OR
#   - a git repo URL (optional)
# - Optionally ensures the user's python scripts dir is on PATH.

usage() {
  cat <<'USAGE'
Usage:
  ./scripts/install_linux.sh [--from-source <path>] [--clone <git_url> [--clone-dir <dir>]]
                             [--pipx] [--no-path]

Examples:
  ./scripts/install_linux.sh
  ./scripts/install_linux.sh --from-source .
  ./scripts/install_linux.sh --pipx
  ./scripts/install_linux.sh --clone <GIT_URL> --clone-dir ~/.local/share/blockbus-src

Notes:
  - Default install method is: python3 -m pip install --user -U <source>
  - If you prefer isolation, use --pipx (requires pipx).
  - --no-path disables PATH edits; you can add it manually later.
USAGE
}

FROM_SOURCE="."
CLONE_URL=""
CLONE_DIR=""
USE_PIPX="0"
NO_PATH="0"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --from-source)
      FROM_SOURCE="${2:-}"; shift 2;;
    --clone)
      CLONE_URL="${2:-}"; shift 2;;
    --clone-dir)
      CLONE_DIR="${2:-}"; shift 2;;
    --pipx)
      USE_PIPX="1"; shift;;
    --no-path)
      NO_PATH="1"; shift;;
    -h|--help)
      usage; exit 0;;
    *)
      echo "Unknown arg: $1" >&2
      usage; exit 2;;
  esac
done

PYTHON_BIN="${PYTHON_BIN:-python3}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "python3 not found. Please install Python 3.10+ and retry." >&2
  exit 1
fi

SRC="$FROM_SOURCE"
if [[ -n "$CLONE_URL" ]]; then
  if [[ -z "$CLONE_DIR" ]]; then
    CLONE_DIR="$HOME/.local/share/blockbus-src"
  fi
  mkdir -p "$(dirname "$CLONE_DIR")"
  if [[ -d "$CLONE_DIR/.git" ]]; then
    echo "[install] Updating existing clone: $CLONE_DIR"
    git -C "$CLONE_DIR" pull --ff-only || true
  else
    echo "[install] Cloning: $CLONE_URL -> $CLONE_DIR"
    git clone "$CLONE_URL" "$CLONE_DIR"
  fi
  SRC="$CLONE_DIR"
fi

echo "[install] Source: $SRC"

METHOD="pip_user"
if [[ "$USE_PIPX" == "1" ]]; then
  METHOD="pipx"
fi

ARGS=("--source" "$SRC" "--method" "$METHOD")
if [[ "$NO_PATH" == "1" ]]; then
  ARGS+=("--no-path")
fi

echo "[install] Delegating to scripts/installer/install_blockbus.py (cross-platform)"
exec "$PYTHON_BIN" "$(dirname "$0")/installer/install_blockbus.py" "${ARGS[@]}"
