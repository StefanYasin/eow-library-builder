#!/usr/bin/env bash
# shellcheck disable=SC1091  # lib.sh is mounted at /scripts inside the container
set -euo pipefail
source /scripts/lib.sh

usage() {
  cat <<'EOF'
Usage: run_phase.sh <phase|all|everything|list>

Phases:
  05_import_existing      Merge an existing library from EOW_IMPORT_SOURCE (default /import)
  10_kiwix_essentials      WikiMed, iFixit, Wiktionary, Wikisource, Wikibooks, Wikivoyage,
                           Appropedia, MDWiki, Stack Exchange packs
  11_kiwix_wikipedia_maxi  Full English Wikipedia maxi with images (~119 GB)
  20_survivor_library      Survivor Library full PDFs via Hugging Face (~209 GB)
  30_archive_org           CD3WD full DVD set + items in urls/archive_items.txt
  40_official_pdfs         Official guides + curated catalogs in urls/catalogs/
  50_banned_declassified   Documents listed in urls/banned_declassified.txt
  60_extras                Extras + public-domain film catalog + custom URL queue
  90_verify                Generate manifest and summary

  all          = 05,10,20,30,40,50,60,90 (safe/standard batch; no 119 GB Wikipedia maxi)
  everything   = all phases including 11 (Wikipedia maxi)

Phases write a marker in $EOW_ROOT/_state/<phase>.done. Re-run with FORCE=1 to ignore markers.
Logs: $EOW_ROOT/_logs/<phase>_<timestamp>.log
EOF
}

run_one() {
  local name="$1" script="$2"
  if [ -f "$STATE_DIR/$name.done" ] && [ "${FORCE:-0}" != "1" ]; then
    log "SKIP $name (already marked done; FORCE=1 to rerun)"
    return 0
  fi
  local stamp logfile
  stamp="$(date -u +%Y%m%d_%H%M%S)"
  logfile="$LOG_DIR/${name}_${stamp}.log"
  log "START $name -> $logfile"
  local rc
  set +e
  bash "/scripts/$script" 2>&1 | tee "$logfile"
  rc="${PIPESTATUS[0]}"
  set -e
  if [ "$rc" -eq 0 ]; then
    mark_done "$name"
    log "DONE $name"
  else
    log "FAILED $name rc=$rc (see $logfile; rerun to resume)"
    return "$rc"
  fi
}

PHASE="${1:-}"
case "$PHASE" in
  ""|-h|--help) usage; exit 0 ;;
  list) usage; exit 0 ;;
  05_import_existing) run_one 05_import_existing 05_import_existing.sh ;;
  10_kiwix_essentials) run_one 10_kiwix_essentials 10_kiwix_essentials.sh ;;
  11_kiwix_wikipedia_maxi) run_one 11_kiwix_wikipedia_maxi 11_kiwix_wikipedia_maxi.sh ;;
  20_survivor_library) run_one 20_survivor_library 20_survivor_library.sh ;;
  30_archive_org) run_one 30_archive_org 30_archive_org.sh ;;
  40_official_pdfs) run_one 40_official_pdfs 40_official_pdfs.sh ;;
  50_banned_declassified) run_one 50_banned_declassified 50_banned_declassified.sh ;;
  60_extras) run_one 60_extras 60_extras.sh ;;
  90_verify) run_one 90_verify 90_verify.sh ;;
  all)
    for spec in "05_import_existing:05_import_existing.sh" "10_kiwix_essentials:10_kiwix_essentials.sh" \
                "20_survivor_library:20_survivor_library.sh" "30_archive_org:30_archive_org.sh" \
                "40_official_pdfs:40_official_pdfs.sh" "50_banned_declassified:50_banned_declassified.sh" \
                "60_extras:60_extras.sh" "90_verify:90_verify.sh"; do
      run_one "${spec%%:*}" "${spec##*:}"
    done
    ;;
  everything)
    for spec in "05_import_existing:05_import_existing.sh" "10_kiwix_essentials:10_kiwix_essentials.sh" \
                "11_kiwix_wikipedia_maxi:11_kiwix_wikipedia_maxi.sh" "20_survivor_library:20_survivor_library.sh" \
                "30_archive_org:30_archive_org.sh" "40_official_pdfs:40_official_pdfs.sh" \
                "50_banned_declassified:50_banned_declassified.sh" "60_extras:60_extras.sh" \
                "90_verify:90_verify.sh"; do
      run_one "${spec%%:*}" "${spec##*:}"
    done
    ;;
  *) echo "Unknown phase: $PHASE" >&2; usage; exit 2 ;;
esac
