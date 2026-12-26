import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("kiwix_resolve_test", ROOT / "scripts" / "kiwix_resolve.py")
kiwix = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kiwix)


def _fake_lister_for_all(targets):
    by_dir = {}
    for prefix, directory, _group, _required in targets:
        by_dir.setdefault(directory, []).append(prefix)
    def lister(directory, timeout):
        return [f"{p}_2025-01.zim" for p in by_dir.get(directory, [])] + [f"{p}_2024-01.zim" for p in by_dir.get(directory, [])]
    return lister


def test_resolve_latest_picks_newest_per_prefix():
    def lister(directory, timeout):
        if directory == "wikipedia":
            return ["wikipedia_en_all_maxi_2025-12.zim", "wikipedia_en_all_maxi_2025-01.zim",
                    "wikipedia_en_medicine_maxi_2025-06.zim", "wikipedia_en_simple_all_maxi_2025-02.zim"]
        if directory == "ifixit":
            return ["ifixit_en_all_2025-03.zim"]
        return []
    res = kiwix.resolve_latest(group="big", lister=lister)
    assert len(res["entries"]) == 1
    entry = res["entries"][0]
    assert entry["prefix"] == "wikipedia_en_all_maxi"
    assert entry["name"] == "wikipedia_en_all_maxi_2025-12.zim"
    assert entry["url"].endswith("/zim/wikipedia/wikipedia_en_all_maxi_2025-12.zim")
    assert entry["group"] == "big" and entry["required"] is True
    assert res["missing"] == []


def test_resolve_latest_marks_missing_required_and_skips_optional():
    res = kiwix.resolve_latest(group="all", lister=lambda d, t: [])
    assert res["entries"] == []
    required = [t[0] for t in kiwix.TARGETS if t[3]]
    optional = [t[0] for t in kiwix.TARGETS if not t[3]]
    assert set(res["missing"]) == set(required)
    assert not set(optional) & set(res["missing"])


def test_resolve_latest_all_with_complete_lister():
    lister = _fake_lister_for_all(kiwix.TARGETS)
    res = kiwix.resolve_latest(group="all", lister=lister)
    assert len(res["entries"]) == len(kiwix.TARGETS)
    assert res["missing"] == []
    for entry in res["entries"]:
        assert entry["name"].startswith(entry["prefix"])
        assert entry["name"].endswith("_2025-01.zim")


def test_download_command_builders_include_rate_limit():
    aria = kiwix.aria2_command("aria2c", "/out", "a.zim", "https://example.com/a.zim", "5M")
    assert "--max-overall-download-limit=5M" in aria and aria[-1] == "https://example.com/a.zim"
    aria_plain = kiwix.aria2_command("aria2c", "/out", "a.zim", "https://example.com/a.zim")
    assert not any("max-overall-download-limit" in x for x in aria_plain)
    curl = kiwix.curl_command("curl", "/out/a.zim", "https://example.com/a.zim", "500K")
    assert "--limit-rate" in curl and "500K" in curl and curl[-1] == "https://example.com/a.zim"
    curl_plain = kiwix.curl_command("curl", "/out/a.zim", "https://example.com/a.zim")
    assert "--limit-rate" not in curl_plain


def test_main_dry_run_writes_manifest(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(kiwix, "list_dir", _fake_lister_for_all(kiwix.TARGETS))
    monkeypatch.setattr(sys, "argv", ["kiwix_resolve.py", "--root", str(tmp_path), "--group", "all", "--dry-run"])
    rc = kiwix.main()
    assert rc == 0
    manifest = (tmp_path / "_state" / "kiwix_sources.tsv").read_text(encoding="utf-8")
    assert manifest.startswith("filename\turl\n")
    assert "wikipedia_en_all_maxi_2025-01.zim" in manifest
    out = capsys.readouterr().out
    assert "resolved" in out and "free space" in out
