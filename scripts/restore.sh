#!/usr/bin/env bash
# Linux/WSL/Git Bash restore script for Event Registration System.
# Usage: bash scripts/restore.sh <backup_file> [target_db]
# Defaults to restoring into a SEPARATE file (data/restored_events.db) so the live DB is untouched.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT_DIR"

echo "=== Event Registration Restore ==="

if [ "$#" -lt 1 ] || [ -z "${1:-}" ]; then
    echo "Usage: bash scripts/restore.sh <backup_file> [target_db]" >&2
    exit 1
fi

BACKUP_FILE="$1"
TARGET="${2:-data/restored_events.db}"

if [ ! -f "$BACKUP_FILE" ] || [ ! -s "$BACKUP_FILE" ]; then
    echo "Error: backup file not found or empty at $BACKUP_FILE" >&2
    exit 1
fi

if [ "$BACKUP_FILE" = "$TARGET" ]; then
    echo "Error: source and target paths must be different." >&2
    exit 1
fi

TARGET_DIR="$(dirname "$TARGET")"
mkdir -p "$TARGET_DIR"
cp "$BACKUP_FILE" "$TARGET"

if [ ! -s "$TARGET" ]; then
    echo "Error: restore copy failed at $TARGET" >&2
    exit 1
fi

echo "Restore completed to separate file: $TARGET"
echo "To run the app against this restored database instead, move it to data/events.db when stopped."
