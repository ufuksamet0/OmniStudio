#!/bin/bash
# OmniStudio backup: WAL checkpoint → DB + assets dir → tgz + sha256.
# Restore always targets a FRESH directory and re-opens the DB to verify.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DATA_DIR="${DATA_DIR:-/tmp/om-data}"
OUT="${OUT:-$ROOT/docs/evidence/omni-backup.tgz}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
echo "== checkpoint (WAL -> db file, else the copy loses recent commits) =="
"$ROOT/services/api/.venv/bin/python" -c "
import sqlite3
c = sqlite3.connect('$DATA_DIR/omni.db')
print('wal_checkpoint:', c.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone())
c.close()"
BK="$TMP/bak"
mkdir -p "$BK"
cp "$DATA_DIR/omni.db" "$BK/omni.db"
mkdir -p "$BK/assets"
if [ -d "$DATA_DIR/assets" ]; then cp -r "$DATA_DIR/assets/." "$BK/assets/"; fi
(cd "$BK" && find . -type f ! -name MANIFEST.sha256 | sort | xargs sha256sum > MANIFEST.sha256)
tar -czf "$OUT" -C "$BK" omni.db assets MANIFEST.sha256
echo "backup: $OUT ($(du -h "$OUT" | cut -f1))"
echo "== verify manifest =="
(cd "$BK" && sha256sum -c MANIFEST.sha256 | tail -n 2)
if [ "${RESTORE_TEST:-0}" = "1" ]; then
  echo "== restore test =="
  RDIR="$(mktemp -d)"
  tar -xzf "$OUT" -C "$RDIR"
  (cd "$RDIR" && sha256sum -c MANIFEST.sha256 | tail -n 1)
  CNT=$(DATA_DIR="$RDIR" "$ROOT/services/api/.venv/bin/python" -c "
import sys; sys.path.insert(0, '$ROOT/services/api')
from app import store
c = store.connect('$RDIR')
print(c.execute('SELECT COUNT(*) FROM jobs').fetchone()[0])")
  echo "restored jobs=$CNT"
  ls "$RDIR/assets" | head -n 3
  rm -rf "$RDIR"
  echo "BACKUP_OK"
fi
