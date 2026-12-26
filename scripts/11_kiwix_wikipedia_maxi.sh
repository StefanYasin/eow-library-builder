#!/usr/bin/env bash
# shellcheck disable=SC1091  # lib.sh is mounted at /scripts inside the container
set -euo pipefail
source /scripts/lib.sh
ensure_dirs
require_cmd python3
log "Checking free space before Wikipedia maxi (~119 GB)..."
df -h "$EOW_ROOT" || true
python3 /scripts/kiwix_resolve.py --root "$EOW_ROOT" --group big
