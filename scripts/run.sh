#!/usr/bin/env bash
# Linux/WSL/Git Bash run script for Event Registration System

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT_DIR"

echo "=== Event Registration and Check-in System ==="

mkdir -p data logs

CANDIDATES=()
if [ -n "${PYTHON_BIN:-}" ]; then
    CANDIDATES+=("$PYTHON_BIN")
fi
CANDIDATES+=(".venv/bin/python" ".venv/Scripts/python.exe" python3 python)

PYTHON_BIN=""
for cand in "${CANDIDATES[@]}"; do
    if [ -x "$cand" ] || command -v "$cand" >/dev/null 2>&1; then
        if "$cand" -c "import sqlite3" >/dev/null 2>&1; then
            PYTHON_BIN="$cand"
            break
        fi
    fi
done

if [ -z "$PYTHON_BIN" ]; then
    echo "Error: Python 3 with sqlite3 is not available or not on PATH." >&2
    exit 1
fi

echo "Using Python: $PYTHON_BIN"

echo "Starting the application (Ctrl+C or menu option 6 to exit)..."
"$PYTHON_BIN" -m src.main
echo "Application exited."
