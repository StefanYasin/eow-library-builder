#!/usr/bin/env bash
# shellcheck disable=SC1091  # lib.sh is mounted at /scripts inside the container
set -euo pipefail
source /scripts/lib.sh
ensure_dirs
require_cmd python3
python3 /scripts/kiwix_resolve.py --root "$EOW_ROOT" --group essentials
