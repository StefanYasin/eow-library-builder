#!/usr/bin/env bash
# Shared helpers for EOW Library Builder phase scripts.

EOW_ROOT="${EOW_ROOT:-/downloads}"
STATE_DIR="$EOW_ROOT/_state"
LOG_DIR="$EOW_ROOT/_logs"
RATE_LIMIT="${EOW_RATE_LIMIT:-}"
mkdir -p "$STATE_DIR" "$LOG_DIR"

log() {
  printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"
}

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    log "ERROR: missing required command: $1"
    exit 1
  fi
}

ensure_dirs() {
  mkdir -p \
    "$EOW_ROOT/Kiwix_ZIM" \
    "$EOW_ROOT/Survivor_Library" \
    "$EOW_ROOT/CD3WD" \
    "$EOW_ROOT/Official_Guides" \
    "$EOW_ROOT/Banned_Declassified" \
    "$EOW_ROOT/Extras"
}

mark_done() {
  local name="$1"
  printf '%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$STATE_DIR/$name.done"
}

download_url_list() {
  # Format per line: relative/path/filename|https://url
  local list_file="$1"
  require_cmd curl
  local failures=0 count=0
  if [ ! -f "$list_file" ]; then
    log "URL list not found: $list_file (nothing to do)"
    return 0
  fi
  while IFS='|' read -r rel url; do
    rel="${rel%%$'\r'}"; url="${url%%$'\r'}"
    rel="$(echo "$rel" | xargs)"
    url="$(echo "$url" | xargs)"
    case "$rel" in ''|\#*) continue ;; esac
    case "$url" in http://*|https://*) ;; *) log "SKIP invalid URL line: $rel|$url"; continue ;; esac
    case "$rel" in /*|*..*) log "SKIP unsafe path: $rel"; continue ;; esac
    count=$((count+1))
    local dest="$EOW_ROOT/$rel"
    mkdir -p "$(dirname "$dest")"
    if [ -s "$dest" ] && [ "${FORCE:-0}" != "1" ]; then
      log "exists: $rel"
      continue
    fi
    log "download: $rel <- $url"
    local curl_args=(-L --fail --retry 5 --retry-delay 5 -C - --create-dirs -A "eow-library-builder/1.2.1")
    if [ -n "$RATE_LIMIT" ]; then
      curl_args+=(--limit-rate "$RATE_LIMIT")
    fi
    if curl "${curl_args[@]}" -o "$dest" "$url"; then
      log "ok: $rel ($(stat -c%s "$dest" 2>/dev/null || echo '?') bytes)"
    else
      log "FAILED: $rel ($url)"
      failures=$((failures+1))
    fi
  done < "$list_file"
  log "URL list complete: $count entries, $failures failures"
  [ "$failures" -eq 0 ]
}
