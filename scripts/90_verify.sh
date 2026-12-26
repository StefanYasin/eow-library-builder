#!/usr/bin/env bash
# shellcheck disable=SC1091  # lib.sh is mounted at /scripts inside the container
set -euo pipefail
source /scripts/lib.sh
ensure_dirs

STAMP="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
OUT="$EOW_ROOT/_state/MANIFEST_generated.tsv"
{
  printf '# Generated %s\n' "$STAMP"
  printf 'relative_path\tsize_bytes\n'
  find "$EOW_ROOT" -type f \
    ! -path "$EOW_ROOT/_state/*" ! -path "$EOW_ROOT/_logs/*" \
    -printf '%P\t%s\n' | sort
} > "$OUT"

log "Manifest written: $OUT ($(grep -vc '^#' "$OUT") lines)"

# Summaries
log "Top-level usage:"
du -sh "$EOW_ROOT"/* 2>/dev/null | sort -h || true
log "Disk:"
df -h "$EOW_ROOT" || true

# Optional SHA-256 manifest (slow; set HASH=1)
if [ "${HASH:-0}" = "1" ]; then
  SUMFILE="$EOW_ROOT/_state/CHECKSUMS_generated.sha256"
  log "Hashing files (HASH=1)... writing $SUMFILE"
  ( cd "$EOW_ROOT" && find . -type f \
      ! -path './_state/*' ! -path './_logs/*' -print0 | sort -z | \
      xargs -0 -r sha256sum ) > "$SUMFILE"
  log "Wrote $(wc -l < "$SUMFILE") checksums"
fi

log "Phase markers:"
ls -1 "$STATE_DIR"/*.done 2>/dev/null || log "(none)"
log "Done."
