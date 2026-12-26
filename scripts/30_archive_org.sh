#!/usr/bin/env bash
# shellcheck disable=SC1091  # lib.sh is mounted at /scripts inside the container
set -euo pipefail
source /scripts/lib.sh
ensure_dirs
require_cmd wget
LIST="/scripts/urls/archive_items.txt"
if [ ! -f "$LIST" ]; then
  log "No archive_items.txt found, skipping."
  exit 0
fi
failures=0
while IFS='|' read -r item subdir; do
  item="$(echo "${item%%$'\r'}" | xargs)"
  subdir="$(echo "${subdir%%$'\r'}" | xargs)"
  case "$item" in ''|\#*) continue ;; esac
  case "$item" in *[!A-Za-z0-9._-]*) log "SKIP invalid archive item id: $item"; continue ;; esac
  case "$subdir" in /*|*..*) log "SKIP unsafe subdir: $subdir"; continue ;; esac
  [ -z "$subdir" ] && subdir="$item"
  dest="$EOW_ROOT/$subdir"
  mkdir -p "$dest"
  url="https://archive.org/download/$item/"
  log "Archive.org item: $item -> $dest"
  wget_args=(-c -r -np -nH --cut-dirs=1 --reject "index.html*,*.torrent,*.xml,_*.sqlite" \
    --user-agent="eow-library-builder/1.2.0" --tries=5 --timeout=30 -P "$dest")
  if [ -n "$RATE_LIMIT" ]; then
    rate_lc="$(printf '%s' "$RATE_LIMIT" | tr 'KMG' 'kmg')"
    wget_args+=(--limit-rate="$rate_lc")
  fi
  if wget "${wget_args[@]}" "$url"; then
    log "ok: $item"
  else
    log "FAILED: $item (rerun to resume)"
    failures=$((failures+1))
  fi
done < "$LIST"
log "Archive.org phase complete with $failures failures."
[ "$failures" -eq 0 ]
