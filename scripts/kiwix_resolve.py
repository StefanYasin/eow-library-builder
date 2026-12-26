#!/usr/bin/env python3
"""Resolve latest Kiwix ZIM files from download.kiwix.org and download them with aria2c.

Usage:
  python3 kiwix_resolve.py --root /downloads --group essentials
  python3 kiwix_resolve.py --root /downloads --group big
  python3 kiwix_resolve.py --root /downloads --group all --dry-run
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request

BASE = "https://download.kiwix.org/zim/"
UA = {"User-Agent": "eow-library-builder/1.2.0"}

# (prefix, directory, group, required)
TARGETS = [
    ("wikipedia_en_all_maxi", "wikipedia", "big", True),
    ("wikipedia_en_medicine_maxi", "wikipedia", "essentials", True),
    ("wiktionary_en_all_nopic", "wiktionary", "essentials", True),
    ("wikibooks_en_all_maxi", "wikibooks", "essentials", True),
    ("wikisource_en_all_maxi", "wikisource", "essentials", True),
    ("wikivoyage_en_all_maxi", "wikivoyage", "essentials", True),
    ("ifixit_en_all", "ifixit", "essentials", True),
    ("appropedia_en_all_maxi", "other", "essentials", True),
    ("mdwiki_en_all_maxi", "other", "essentials", True),
    ("outdoors.stackexchange", "stack_exchange", "essentials", True),
    ("diy.stackexchange", "stack_exchange", "essentials", True),
    ("gardening.stackexchange", "stack_exchange", "essentials", True),
    ("cooking.stackexchange", "stack_exchange", "essentials", True),
    ("woodworking.stackexchange", "stack_exchange", "essentials", True),
    ("mechanics.stackexchange", "stack_exchange", "essentials", True),
    ("electronics.stackexchange", "stack_exchange", "essentials", True),
    ("biology.stackexchange", "stack_exchange", "essentials", True),
    ("earthscience.stackexchange", "stack_exchange", "essentials", True),
    ("physics.stackexchange", "stack_exchange", "essentials", True),
    ("medicalsciences.stackexchange", "stack_exchange", "essentials", True),
    ("chemistry.stackexchange", "stack_exchange", "essentials", True),
    ("sustainability.stackexchange", "stack_exchange", "essentials", True),
    ("ham.stackexchange", "stack_exchange", "essentials", True),
    ("crafts.stackexchange", "stack_exchange", "essentials", True),
    ("wikipedia_en_simple_all_maxi", "wikipedia", "essentials", False),
    ("cd3wdproject.org_en_all", "other", "essentials", False),
]


def log(msg):
    print(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), msg, flush=True)


def list_dir(directory, timeout=45):
    url = BASE + directory + "/"
    try:
        req = urllib.request.Request(url, headers=UA)
        html = urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "replace")
        return sorted(set(re.findall(r'href="([^"]+\.zim)"', html)))
    except Exception as e:
        log(f"WARN cannot list {url}: {e}")
        return []


def resolve_latest(group="all", lister=None, timeout=45):
    """Return the latest ZIM name/url for every target in the requested group.

    lister(directory, timeout) -> sorted list of .zim file names (injectable for tests).
    """
    lister = lister or list_dir
    cache = {}
    entries = []
    missing = []
    for prefix, directory, target_group, required in TARGETS:
        if group != "all" and target_group != group:
            continue
        if directory not in cache:
            cache[directory] = lister(directory, timeout)
        names = [n for n in cache[directory] if n.startswith(prefix)]
        if not names:
            if required:
                missing.append(prefix)
                log(f"MISSING required ZIM pattern not found: {prefix} in {directory}")
            else:
                log(f"optional ZIM not available: {prefix}")
            continue
        names.sort()
        name = names[-1]
        entries.append({
            "prefix": prefix, "directory": directory, "group": target_group,
            "required": required, "name": name, "url": BASE + directory + "/" + name,
        })
    return {"entries": entries, "missing": missing}


def remote_size(url, timeout=45):
    try:
        req = urllib.request.Request(url, method="HEAD", headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            cl = r.headers.get("Content-Length")
            return int(cl) if cl else None
    except Exception:
        return None


def aria2_command(aria2, outdir, name, url, rate_limit=""):
    cmd = [aria2, "--continue=true", "--auto-file-renaming=false", "--allow-overwrite=true",
           "--file-allocation=none", "--max-connection-per-server=4", "--split=4",
           "--min-split-size=1M", "--console-log-level=warn", "--summary-interval=15",
           "--dir", outdir, "--out", name]
    if rate_limit:
        cmd.append(f"--max-overall-download-limit={rate_limit}")
    cmd.append(url)
    return cmd


def curl_command(curl, dest, url, rate_limit=""):
    cmd = [curl, "-L", "--fail", "--retry", "5", "--retry-delay", "5", "-C", "-", "-o", dest]
    if rate_limit:
        cmd += ["--limit-rate", rate_limit]
    cmd.append(url)
    return cmd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.environ.get("EOW_ROOT", "/downloads"))
    ap.add_argument("--group", choices=["essentials", "big", "all"], default="all")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    outdir = os.path.join(args.root, "Kiwix_ZIM")
    state = os.path.join(args.root, "_state")
    os.makedirs(outdir, exist_ok=True)
    os.makedirs(state, exist_ok=True)

    resolved = resolve_latest(args.group)
    entries = resolved["entries"]
    failed_missing = resolved["missing"]

    manifest = os.path.join(state, "kiwix_sources.tsv")
    with open(manifest, "w", encoding="utf-8") as f:
        f.write("filename\turl\n")
        for entry in entries:
            f.write(f"{entry['name']}\t{entry['url']}\n")

    free = shutil.disk_usage(args.root).free / (1024 ** 3)
    log(f"resolved {len(entries)} ZIM files; free space: {free:.1f} GB")
    for entry in entries:
        log(f"  {entry['name']}  {entry['url']}")

    if args.dry_run:
        return 1 if failed_missing else 0

    aria2 = shutil.which("aria2c")
    curl = shutil.which("curl")
    rate_limit = os.environ.get("EOW_RATE_LIMIT", "").strip()

    dl_failed = 0
    for idx, entry in enumerate(entries, 1):
        name, url = entry["name"], entry["url"]
        dest = os.path.join(outdir, name)
        rsize = remote_size(url)
        if os.path.exists(dest) and rsize and os.path.getsize(dest) == rsize:
            log(f"already complete: {name} ({rsize / 1024 ** 3:.2f} GB)")
            continue
        if rsize:
            log(f"downloading {idx}/{len(entries)}: {name} ({rsize / 1024 ** 3:.2f} GB)...")
        else:
            log(f"downloading {idx}/{len(entries)}: {name}...")
        if aria2:
            cmd = aria2_command(aria2, outdir, name, url, rate_limit)
            rc = subprocess.call(cmd)
        elif curl:
            rc = subprocess.call(curl_command(curl, dest, url, rate_limit))
        else:
            log("ERROR: neither aria2c nor curl available")
            return 2
        if rc != 0:
            log(f"FAILED: {name} (rc={rc}; rerun phase to resume)")
            dl_failed += 1
        else:
            log(f"complete: {name}")

    if failed_missing:
        log("missing required targets: " + ", ".join(failed_missing))
    if dl_failed:
        log(f"finished with {dl_failed} download failures")
        return 1
    if failed_missing:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
