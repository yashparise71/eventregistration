#!/usr/bin/env bash
# Linux/WSL/Git Bash backup script for Event Registration System.
# Backs up a stopped SQLite database file and retains only the last 5 backups.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT_DIR"

echo "=== Event Registration Backup ==="

BACKUP_DIR="${BACKUP_DIR:-backups}"
DB="${1:-data/events.db}"

if [ ! -f "$DB" ] || [ ! -s "$DB" ]; then
    echo "Error: database file not found or empty at $DB" >&2
    echo "Run the application first to create the database (and stop it before backing up)." >&2
    exit 1
fi

mkdir -p "$BACKUP_DIR"

TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
FILENAME="events_${TIMESTAMP}.db"
counter=1
while [ -e "$BACKUP_DIR/$FILENAME" ]; do
    FILENAME="events_${TIMESTAMP}_${counter}.db"
    counter=$((counter + 1))
done

TARGET="$BACKUP_DIR/$FILENAME"
cp "$DB" "$TARGET"

if [ ! -s "$TARGET" ]; then
    echo "Error: backup copy failed at $TARGET" >&2
    exit 1
fi

echo "Backup created: $TARGET"

(
    cd "$BACKUP_DIR"
    ls -1t events_*.db 2>/dev/null | tail -n +6 | while IFS= read -r old; do
        if [ -n "$old" ]; then
            rm -f -- "$old"
        fi
    done
)

echo "Backup completed. Latest 5 backups retained."
