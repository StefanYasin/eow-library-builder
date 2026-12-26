#!/usr/bin/env bash
set -euo pipefail
source /scripts/lib.sh
ensure_dirs
download_url_list "/scripts/urls/banned_declassified.txt"
