#!/usr/bin/env bash
# shellcheck disable=SC1091  # lib.sh is mounted at /scripts inside the container
set -euo pipefail
source /scripts/lib.sh
ensure_dirs

SRC="${EOW_IMPORT_SOURCE:-/import}"
if [ ! -d "$SRC" ] || [ -z "$(ls -A "$SRC" 2>/dev/null)" ]; then
  log "Import source not configured or empty ($SRC); skipping existing-library import."
  exit 0
fi

SRC_REAL="$(realpath "$SRC")"
DEST_REAL="$(realpath "$EOW_ROOT")"
if [ "$SRC_REAL" = "$DEST_REAL" ]; then
  log "Import source is the library root itself ($SRC); skipping."
  exit 0
fi

require_cmd rsync
log "Importing existing library from $SRC -> $EOW_ROOT (existing files are kept)..."
rsync -a --ignore-existing --prune-empty-dirs \
  --exclude='/_state/' --exclude='/_logs/' --exclude='/lost+found/' \
  --info=progress2 "$SRC"/ "$EOW_ROOT"/
log "Existing-library import complete."
