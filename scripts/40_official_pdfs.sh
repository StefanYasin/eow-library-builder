#!/usr/bin/env bash
# shellcheck disable=SC1091  # lib.sh is mounted at /scripts inside the container
set -euo pipefail
source /scripts/lib.sh
ensure_dirs
rc=0
for f in \
  /scripts/urls/official_pdfs.txt \
  /scripts/urls/catalogs/preparedness.txt \
  /scripts/urls/catalogs/medical.txt \
  /scripts/urls/catalogs/maps.txt; do
  if [ -f "$f" ]; then
    download_url_list "$f" || rc=1
  fi
done
exit "$rc"
