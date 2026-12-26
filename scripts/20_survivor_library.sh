#!/usr/bin/env bash
# shellcheck disable=SC1091  # lib.sh is mounted at /scripts inside the container
set -euo pipefail
source /scripts/lib.sh
ensure_dirs
require_cmd hf
log "Starting Survivor Library full PDF download (~209 GB) from Hugging Face..."
if [ -n "${EOW_RATE_LIMIT:-}" ]; then
  log "NOTE: EOW_RATE_LIMIT applies to aria2/curl/wget phases; Hugging Face downloads do not support a rate cap."
fi
export HF_HUB_DISABLE_TELEMETRY=1
mkdir -p "$EOW_ROOT/Survivor_Library"
hf download SFRNai/survivor-library-pdfs \
  --repo-type dataset \
  --local-dir "$EOW_ROOT/Survivor_Library"
log "Survivor Library download completed/updated."
