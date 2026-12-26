#!/usr/bin/env bash
# shellcheck disable=SC1091  # lib.sh is mounted at /scripts inside the container
# shellcheck disable=SC2009,SC2012  # ps/ls output is for human-readable status only
set -euo pipefail
source /scripts/lib.sh

echo "=== EOW toolbox status $(date -u +%Y-%m-%dT%H:%M:%SZ) ==="
echo "Root: $EOW_ROOT"
echo
echo "--- Disk ---"
df -h "$EOW_ROOT" || true
echo
echo "--- Top-level dirs ---"
du -sh "$EOW_ROOT"/* 2>/dev/null | sort -h || true
echo
echo "--- Phase markers ---"
for p in 05_import_existing 10_kiwix_essentials 11_kiwix_wikipedia_maxi 20_survivor_library 30_archive_org 40_official_pdfs 50_banned_declassified 60_extras 90_verify; do
  if [ -f "$STATE_DIR/$p.done" ]; then
    printf 'DONE  %-28s %s\n' "$p" "$(cat "$STATE_DIR/$p.done")"
  else
    printf 'TODO  %s\n' "$p"
  fi
done
echo
echo "--- Active download processes ---"
ps -eo pid,etimes,cmd | grep -E 'aria2c|curl|wget|hf download|python3 /scripts/kiwix' | grep -v grep || echo "(none)"
echo
echo "--- Recent logs ---"
ls -1t "$LOG_DIR" 2>/dev/null | head -10 || true
for f in $(ls -1t "$LOG_DIR"/*.log 2>/dev/null | head -2); do
  echo "### $f"
  tail -n 8 "$f" || true
done
