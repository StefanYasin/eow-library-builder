#!/usr/bin/env bash
set -euo pipefail
source /scripts/lib.sh
ensure_dirs
rc=0
download_url_list "/scripts/urls/extras.txt" || rc=1
download_url_list "$STATE_DIR/custom_urls.txt" || rc=1
exit "$rc"
