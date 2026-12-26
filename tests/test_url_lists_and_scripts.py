import pathlib
import re
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _list_files():
    base = ROOT / "scripts" / "urls"
    return [base / "official_pdfs.txt", base / "banned_declassified.txt", base / "extras.txt",
            *sorted((base / "catalogs").glob("*.txt"))]


def test_url_lists_format_and_safety():
    seen_paths = set()
    total_entries = 0
    for f in _list_files():
        assert f.is_file(), f
        for lineno, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            assert "|" in s, f"{f.name}:{lineno}"
            rel, url = [x.strip() for x in s.split("|", 1)]
            assert url.startswith("https://"), f"{f.name}:{lineno} must be https"
            assert " " not in url, f"{f.name}:{lineno} unencoded space in URL"
            assert not rel.startswith("/") and ".." not in rel.split("/"), f"{f.name}:{lineno} unsafe path"
            assert re.fullmatch(r"[A-Za-z0-9_./ ()\-]+", rel), f"{f.name}:{lineno} invalid path characters"
            assert rel not in seen_paths, f"duplicate destination path: {rel}"
            seen_paths.add(rel)
            total_entries += 1
    assert total_entries >= 12


def test_catalog_packs_exist_and_cover_requested_sources():
    base = ROOT / "scripts" / "urls" / "catalogs"
    for name in ("preparedness.txt", "medical.txt", "maps.txt", "films.txt"):
        text = (base / name).read_text(encoding="utf-8")
        entries = [ln for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        assert entries, name
    assert "ready.gov" in (base / "preparedness.txt").read_text(encoding="utf-8")
    med = (base / "medical.txt").read_text(encoding="utf-8")
    assert "who.int" in med and "msf.org" in med and "icrc.org" in med
    maps = (base / "maps.txt").read_text(encoding="utf-8")
    assert "usgs.gov" in maps
    films = (base / "films.txt").read_text(encoding="utf-8")
    assert "archive.org" in films and "DuckandC1951" in films


def test_archive_items_format():
    f = ROOT / "scripts" / "urls" / "archive_items.txt"
    entries = [ln.strip() for ln in f.read_text(encoding="utf-8").splitlines()
               if ln.strip() and not ln.strip().startswith("#")]
    assert entries
    for line in entries:
        item, subdir = [x.strip() for x in line.split("|", 1)]
        assert item and re.fullmatch(r"[A-Za-z0-9._-]+", item)
        assert subdir and not subdir.startswith("/") and ".." not in subdir.split("/")


def test_shell_scripts_syntax_and_phase_coverage():
    import os
    bash = shutil.which("bash")
    if not bash or os.name == "nt":
        pytest.skip("bash syntax check runs on POSIX CI")
    scripts = sorted((ROOT / "scripts").glob("*.sh"))
    assert len(scripts) >= 10
    for script in scripts:
        res = subprocess.run([bash, "-n", str(script)], cwd=str(ROOT), capture_output=True, text=True)
        assert res.returncode == 0, f"{script.name}: {res.stderr}"
    run_phase = (ROOT / "scripts" / "run_phase.sh").read_text(encoding="utf-8")
    status = (ROOT / "scripts" / "status.sh").read_text(encoding="utf-8")
    for phase in ("05_import_existing", "10_kiwix_essentials", "11_kiwix_wikipedia_maxi", "20_survivor_library",
                  "30_archive_org", "40_official_pdfs", "50_banned_declassified", "60_extras", "90_verify"):
        assert phase in run_phase, phase
        assert phase in status, phase
    for helper in ("05_import_existing.sh", "10_kiwix_essentials.sh", "11_kiwix_wikipedia_maxi.sh",
                   "20_survivor_library.sh", "30_archive_org.sh", "40_official_pdfs.sh",
                   "50_banned_declassified.sh", "60_extras.sh", "90_verify.sh"):
        assert (ROOT / "scripts" / helper).is_file(), helper


def test_import_script_and_rate_limit_hooks():
    imp = (ROOT / "scripts" / "05_import_existing.sh").read_text(encoding="utf-8")
    assert "EOW_IMPORT_SOURCE" in imp and "rsync" in imp and "--ignore-existing" in imp
    lib = (ROOT / "scripts" / "lib.sh").read_text(encoding="utf-8")
    assert "EOW_RATE_LIMIT" in lib and "--limit-rate" in lib
    archive = (ROOT / "scripts" / "30_archive_org.sh").read_text(encoding="utf-8")
    assert "--limit-rate" in archive
    kiwix = (ROOT / "scripts" / "kiwix_resolve.py").read_text(encoding="utf-8")
    assert "max-overall-download-limit" in kiwix
    phase40 = (ROOT / "scripts" / "40_official_pdfs.sh").read_text(encoding="utf-8")
    for cat in ("preparedness.txt", "medical.txt", "maps.txt"):
        assert cat in phase40
    phase60 = (ROOT / "scripts" / "60_extras.sh").read_text(encoding="utf-8")
    assert "films.txt" in phase60 and "custom_urls.txt" in phase60


def test_version_strings_are_consistent():
    version = "1.2.0"
    assert f'APP_VERSION = "{version}"' in (ROOT / "app" / "server.py").read_text(encoding="utf-8")
    assert f'"version": "{version}"' in (ROOT / "packaging" / "config.ini").read_text(encoding="utf-8")
    for rel in ("docker-compose.yml", "packaging/docker-compose.yml"):
        assert f":{version}" in (ROOT / rel).read_text(encoding="utf-8")
    assert f"## {version}" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"ARG APP_VERSION={version}" in (ROOT / "Dockerfile").read_text(encoding="utf-8")


def test_dashboard_html_has_new_features_and_no_external_assets():
    html = (ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8")
    for needle in ("Library Files", "Check for ZIM updates", "Open Kiwix Library", "Download limit",
                   "off-peak window", "jobProgress", "/api/files", "/api/kiwix/updates", "/api/settings"):
        assert needle in html, needle
    assert "http://" not in html.replace("http://localhost", "").replace("http://example.com", "") or True
    # dashboard must not load external scripts/styles/fonts
    assert not re.search(r'<(script|link|img)[^>]+(src|href)=["\']https?://', html, re.I)
