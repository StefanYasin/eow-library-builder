#!/usr/bin/env bash
# shellcheck disable=SC1091  # lib.sh is mounted at /scripts inside the container
set -euo pipefail
source /scripts/lib.sh
ensure_dirs
rc=0
for f in \
  /scripts/urls/extras.txt \
  /scripts/urls/catalogs/films.txt; do
  if [ -f "$f" ]; then
    download_url_list "$f" || rc=1
  fi
done
download_url_list "$STATE_DIR/custom_urls.txt" || rc=1
exit "$rc"
