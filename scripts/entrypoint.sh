#!/usr/bin/env bash
# Container entrypoint: run the EOW dashboard and a lightweight kiwix-serve
# supervisor in the same container, so the TOS package only needs one service
# and one trusted Docker Hub image. kiwix-serve only starts once at least one
# ZIM file exists, and restarts whenever the set of ZIM files changes.
set -euo pipefail

KIWIX_PORT="${EOW_KIWIX_PORT:-8081}"
ZIM_DIR="${EOW_ROOT:-/data/EOW-Library}/Kiwix_ZIM"

if [ "${EOW_KIWIX_SERVE:-1}" = "1" ] && command -v kiwix-serve >/dev/null 2>&1; then
  (
    last=""
    kiwix_pid=""
    while true; do
      zims=()
      if [ -d "$ZIM_DIR" ]; then
        mapfile -d '' -t zims < <(find "$ZIM_DIR" -maxdepth 1 -type f -name '*.zim' -print0 2>/dev/null | sort -z)
      fi
      if [ -n "$kiwix_pid" ] && ! kill -0 "$kiwix_pid" 2>/dev/null; then
        kiwix_pid=""
        last=""
      fi
      current="${zims[*]-}"
      if [ "${#zims[@]}" -gt 0 ] && [ "$current" != "$last" ]; then
        if [ -n "$kiwix_pid" ]; then
          kill "$kiwix_pid" 2>/dev/null || true
          wait "$kiwix_pid" 2>/dev/null || true
        fi
        last="$current"
        kiwix-serve --port="$KIWIX_PORT" "${zims[@]}" &
        kiwix_pid=$!
      fi
      sleep 15
    done
  ) &
fi

exec python3 /app/server.py
