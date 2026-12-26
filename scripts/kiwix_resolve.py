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
UA = {"User-Agent": "eow-toolbox/1.0"}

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


def list_dir(directory):
    url = BASE + directory + "/"
    try:
        req = urllib.request.Request(url, headers=UA)
        html = urllib.request.urlopen(req, timeout=45).read().decode("utf-8", "replace")
        return sorted(set(re.findall(r'href="([^"]+\.zim)"', html)))
    except Exception as e:
        log(f"WARN cannot list {url}: {e}")
        return []


def remote_size(url):
    try:
        req = urllib.request.Request(url, method="HEAD", headers=UA)
        with urllib.request.urlopen(req, timeout=45) as r:
            cl = r.headers.get("Content-Length")
            return int(cl) if cl else None
    except Exception:
        return None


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

    cache = {}
    resolved = []
    failed_missing = []
    for prefix, directory, group, required in TARGETS:
        if args.group != "all" and group != args.group:
            continue
        if directory not in cache:
            cache[directory] = list_dir(directory)
        names = [n for n in cache[directory] if n.startswith(prefix)]
        if not names:
            if required:
                failed_missing.append(prefix)
                log(f"MISSING required ZIM pattern not found: {prefix} in {directory}")
            else:
                log(f"optional ZIM not available: {prefix}")
            continue
        names.sort()
        name = names[-1]
        url = BASE + directory + "/" + name
        resolved.append((name, url))

    manifest = os.path.join(state, "kiwix_sources.tsv")
    with open(manifest, "w", encoding="utf-8") as f:
        f.write("filename\turl\n")
        for name, url in resolved:
            f.write(f"{name}\t{url}\n")

    free = shutil.disk_usage(args.root).free / (1024 ** 3)
    log(f"resolved {len(resolved)} ZIM files; free space: {free:.1f} GB")
    for name, url in resolved:
        log(f"  {name}  {url}")

    if args.dry_run:
        return 1 if failed_missing else 0

    aria2 = shutil.which("aria2c")
    curl = shutil.which("curl")

    dl_failed = 0
    for name, url in resolved:
        dest = os.path.join(outdir, name)
        rsize = remote_size(url)
        if os.path.exists(dest) and rsize and os.path.getsize(dest) == rsize:
            log(f"already complete: {name} ({rsize/1024**3:.2f} GB)")
            continue
        if rsize:
            log(f"downloading: {name} ({rsize/1024**3:.2f} GB)...")
        else:
            log(f"downloading: {name}...")
        if aria2:
            cmd = [aria2, "--continue=true", "--auto-file-renaming=false", "--allow-overwrite=true",
                   "--file-allocation=none", "--max-connection-per-server=4", "--split=4",
                   "--min-split-size=1M", "--console-log-level=warn", "--summary-interval=60",
                   "--dir", outdir, "--out", name, url]
            rc = subprocess.call(cmd)
        elif curl:
            rc = subprocess.call([curl, "-L", "--fail", "--retry", "5", "--retry-delay", "5",
                                  "-C", "-", "-o", dest, url])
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
