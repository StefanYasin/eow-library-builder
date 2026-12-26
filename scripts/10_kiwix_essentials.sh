#!/usr/bin/env bash
set -euo pipefail
source /scripts/lib.sh
ensure_dirs
require_cmd python3
python3 /scripts/kiwix_resolve.py --root "$EOW_ROOT" --group essentials
