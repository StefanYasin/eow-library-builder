#!/usr/bin/env bash
set -euo pipefail
source /scripts/lib.sh
ensure_dirs
require_cmd hf
log "Starting Survivor Library full PDF download (~209 GB) from Hugging Face..."
export HF_HUB_DISABLE_TELEMETRY=1
mkdir -p "$EOW_ROOT/Survivor_Library"
hf download SFRNai/survivor-library-pdfs \
  --repo-type dataset \
  --local-dir "$EOW_ROOT/Survivor_Library"
log "Survivor Library download completed/updated."
