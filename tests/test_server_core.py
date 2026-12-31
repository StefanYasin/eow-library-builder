import collections
import os
import time

from helpers import http_call


def test_health_and_index_are_public(srv, http):
    status, body, _ = http_call(http, "/health", token=None)
    assert status == 200 and body["ok"] is True and body["version"] == srv.APP_VERSION
    status, body, _ = http_call(http, "/", token=None)
    assert status == 200 and "EOW Library Builder" in body
    status, _, _ = http_call(http, "/favicon.ico", token=None)
    assert status == 204
    status, body, _ = http_call(http, "/nope", token=None)
    assert status == 404 and body["error"] == "not found"


def test_api_requires_token_header_or_query(srv, http):
    status, body, rh = http_call(http, "/api/status", token=None)
    assert status == 401 and body["auth_required"] is True and "WWW-Authenticate" in rh
    status, body, _ = http_call(http, "/api/status", token="wrong")
    assert status == 401
    status, body, _ = http_call(http, "/api/status")
    assert status == 200 and body["app"] == srv.APP_NAME
    status, body, _ = http_call(http, "/api/status", token=None, headers={"X-EOW-Token": None}, )
    assert status == 401
    status, body, _ = http_call(http, "/api/status?token=test-token", token=None)
    assert status == 200


def test_csrf_checks_on_post(srv, http):
    status, body, _ = http_call(http, "/api/urls", method="POST",
                                headers={"X-Requested-With": None}, body={"url": "https://example.com/a.pdf"})
    assert status == 403
    status, body, _ = http_call(http, "/api/urls", method="POST",
                                headers={"Origin": "http://evil.example"}, body={"url": "https://example.com/a.pdf"})
    assert status == 403
    status, body, _ = http_call(http, "/api/urls", method="POST", body={"url": "https://example.com/a.pdf"})
    assert status == 200 and body["ok"] is True
    assert body["path"] == "Extras/Custom/a.pdf"


def test_custom_url_queue_validation_and_duplicates(srv, http):
    for bad in ({"url": "ftp://example.com/a.pdf"}, {"url": "https://example.com/a.pdf", "filename": "../evil"},
                {"url": "https://example.com/a.pdf", "filename": "bad|name.pdf"}):
        status, body, _ = http_call(http, "/api/urls", method="POST", body=bad)
        assert status == 400 and "error" in body
    body = {"url": "https://example.com/x.pdf"}
    status, res, _ = http_call(http, "/api/urls", method="POST", body=body)
    assert status == 200 and res["path"] == "Extras/Custom/x.pdf" and res["duplicate"] is False
    status, res, _ = http_call(http, "/api/urls", method="POST", body=body)
    assert status == 200 and res["duplicate"] is True
    status, res, _ = http_call(http, "/api/urls")
    assert status == 200 and len(res["urls"]) == 1
    assert res["urls"][0]["path"] == "Extras/Custom/x.pdf"


def test_status_payload_shape(srv, http):
    (srv.EOW_ROOT and os.makedirs(os.path.join(srv.EOW_ROOT, "Kiwix_ZIM"), exist_ok=True))
    status, body, _ = http_call(http, "/api/status")
    assert status == 200
    assert body["version"] == srv.APP_VERSION
    ids = [p["id"] for p in body["phases"]]
    assert "05_import_existing" in ids and "90_verify" in ids
    assert body["job"]["running"] is False and body["job"]["pending"] is False
    assert body["settings"]["schedule_start"] == "23:00"
    assert body["auth_required"] is True
    assert "phase_estimates" in body and "folders" in body


def test_settings_get_post_and_validation(srv, http):
    status, body, _ = http_call(http, "/api/settings")
    assert status == 200 and body["settings"]["rate_limit"] == ""
    status, body, _ = http_call(http, "/api/settings", method="POST", body={
        "rate_limit": "5m", "schedule_enabled": True, "schedule_start": "22:30", "schedule_end": "06:15"})
    assert status == 200
    assert body["settings"]["rate_limit"] == "5M"
    assert body["settings"]["schedule_enabled"] is True
    assert srv.load_settings()["schedule_start"] == "22:30"
    for bad in ({"rate_limit": "fast"}, {"rate_limit": "0.5X"}, {"schedule_start": "25:99"},
                {"schedule_end": "noon"}):
        status, body, _ = http_call(http, "/api/settings", method="POST", body=bad)
        assert status == 400, bad
    # valid partial update keeps previous fields
    status, body, _ = http_call(http, "/api/settings", method="POST", body={"rate_limit": ""})
    assert status == 200 and body["settings"]["schedule_enabled"] is True


def test_schedule_window_logic(srv):
    day = {"schedule_enabled": True, "schedule_start": "09:00", "schedule_end": "17:00"}
    t_in = time.mktime((2026, 1, 1, 12, 0, 0, 0, 0, -1))
    t_out = time.mktime((2026, 1, 1, 20, 0, 0, 0, 0, -1))
    assert srv.in_schedule_window(t_in, day) is True
    assert srv.in_schedule_window(t_out, day) is False
    night = {"schedule_enabled": True, "schedule_start": "23:00", "schedule_end": "07:00"}
    t_late = time.mktime((2026, 1, 1, 23, 30, 0, 0, 0, -1))
    t_early = time.mktime((2026, 1, 1, 3, 0, 0, 0, 0, -1))
    t_mid = time.mktime((2026, 1, 1, 12, 0, 0, 0, 0, -1))
    assert srv.in_schedule_window(t_late, night) is True
    assert srv.in_schedule_window(t_early, night) is True
    assert srv.in_schedule_window(t_mid, night) is False
    assert srv.in_schedule_window(t_mid, {"schedule_enabled": False}) is True
    assert srv.in_schedule_window(t_mid, {"schedule_enabled": True, "schedule_start": "10:00", "schedule_end": "10:00"}) is True
    assert srv.seconds_until_window(t_mid, night) > 0
    assert srv.seconds_until_window(t_late, night) == 0
    assert srv.seconds_until_window(t_out, day) > 0


def test_env_settings_defaults(srv, monkeypatch):
    monkeypatch.setenv("EOW_RATE_LIMIT", "750k")
    monkeypatch.setenv("EOW_SCHEDULE", "01:00-05:00")
    s = srv.load_settings()
    assert s["rate_limit"] == "750K" and s["schedule_enabled"] is True and s["schedule_start"] == "01:00"
    monkeypatch.setenv("EOW_RATE_LIMIT", "nonsense")
    monkeypatch.setenv("EOW_SCHEDULE", "bad")
    s = srv.load_settings()
    assert s["rate_limit"] == "" and s["schedule_enabled"] is False


def test_run_validation_and_low_space(srv, http, monkeypatch):
    status, body, _ = http_call(http, "/api/run", method="POST", body={"phase": "nope"})
    assert status == 400
    usage = collections.namedtuple("usage", "total used free")
    monkeypatch.setattr(srv.subprocess, "Popen", lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not spawn")))
    monkeypatch.setattr(srv.shutil, "disk_usage", lambda _p: usage(1000, 999, 1024 ** 3))
    status, body, _ = http_call(http, "/api/run", method="POST", body={"phase": "10_kiwix_essentials"})
    assert status == 409 and body["code"] == "low_space" and "Insufficient" in body["error"]
    monkeypatch.setattr(srv.shutil, "disk_usage", lambda _p: usage(1000, 10, 10 * 1024 ** 3))
    status, body, _ = http_call(http, "/api/run", method="POST", body={"phase": "10_kiwix_essentials"})
    assert status == 409 and body["code"] == "low_space" and "Low free space" in body["error"]
    status, body, _ = http_call(http, "/api/stop", method="POST")
    assert status == 200 and body["stopped"] is False


def test_run_disk_usage_pass_and_fake_process(srv, http, monkeypatch):
    usage = collections.namedtuple("usage", "total used free")
    monkeypatch.setattr(srv.shutil, "disk_usage", lambda _p: usage(1000, 10, 2 * 1024 ** 4))

    class FakeProc:
        def __init__(self):
            self.pid = 4242
            self.terminated = False
            self._rc = None
            import threading
            self._evt = threading.Event()

        def poll(self):
            return self._rc

        def terminate(self):
            self.terminated = True
            self._rc = -15
            self._evt.set()

        def wait(self):
            self._evt.wait(5)
            return self._rc if self._rc is not None else 0

    calls = []

    def fake_popen(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return FakeProc()

    monkeypatch.setattr(srv.subprocess, "Popen", fake_popen)
    status, body, _ = http_call(http, "/api/run", method="POST", body={"phase": "10_kiwix_essentials", "force": True})
    assert status == 200 and body["ok"] is True and body["pid"] == 4242
    assert calls and calls[0][0][-1] == "10_kiwix_essentials"
    assert calls[0][0][-2].replace("\\", "/").endswith("/scripts/run_phase.sh")
    assert calls[0][1]["env"]["FORCE"] == "1"
    status, st, _ = http_call(http, "/api/status")
    assert st["job"]["running"] is True and st["job"]["phase"] == "10_kiwix_essentials"
    # busy rejection
    status, body, _ = http_call(http, "/api/run", method="POST", body={"phase": "90_verify"})
    assert status == 409 and body["code"] == "busy"
    status, body, _ = http_call(http, "/api/stop", method="POST")
    assert status == 200 and body["stopped"] is True
    time.sleep(0.1)
    status, st, _ = http_call(http, "/api/status")
    assert st["job"]["running"] is False and st["job"]["returncode"] == -15


def test_scheduled_job_and_cancel(srv, http, monkeypatch):
    usage = collections.namedtuple("usage", "total used free")
    monkeypatch.setattr(srv.shutil, "disk_usage", lambda _p: usage(1000, 10, 2 * 1024 ** 4))
    srv.save_settings({"schedule_enabled": True})
    monkeypatch.setattr(srv, "in_schedule_window", lambda now=None, settings=None: False)
    monkeypatch.setattr(srv, "seconds_until_window", lambda now=None, settings=None: 3600)
    monkeypatch.setattr(srv.subprocess, "Popen", lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not spawn")))
    status, body, _ = http_call(http, "/api/run", method="POST", body={"phase": "10_kiwix_essentials"})
    assert status == 200 and body["pending"] is True and body["scheduled_for"] > time.time()
    status, st, _ = http_call(http, "/api/status")
    assert st["job"]["pending"] is True and st["job"]["running"] is False
    assert st["job"]["phase"] == "10_kiwix_essentials"
    status, body, _ = http_call(http, "/api/run", method="POST", body={"phase": "90_verify"})
    assert status == 409 and body["code"] == "busy"
    status, body, _ = http_call(http, "/api/stop", method="POST")
    assert status == 200 and body["stopped"] is True
    status, st, _ = http_call(http, "/api/status")
    assert st["job"]["pending"] is False and st["job"]["cancelled"] is True
    # settings include schedule state
    status, body, _ = http_call(http, "/api/settings")
    assert status == 200 and body["settings"]["schedule_enabled"] is True
    assert body["schedule_active"] is False


def test_progress_helpers(srv):
    assert srv.parse_size("1.5", "GiB") == 1.5 * 1024 ** 3
    assert srv.parse_size("200", "KB") == 200000
    assert srv.parse_eta_text("1h2m3s") == 3723
    assert srv.parse_eta_text("4m") == 240
    assert srv.parse_eta_text("02:03") == 123
    assert srv.parse_eta_text("") is None
    line = "[#2089b0 1.2GiB/4.5GiB(27%) CN:4 DL:12MiB ETA:4m]\n"
    hint = srv.parse_log_progress(line)
    assert hint["source"] == "aria2" and hint["percent"] == 27.0
    assert hint["bytes_expected"] == int(4.5 * 1024 ** 3)
    assert hint["rate_bps"] == 12 * 1024 ** 2 and hint["eta_seconds"] == 240
    tq = "45%|#### | 7.2G/16.0G [01:02<01:20, 3.4MB/s]"
    hint2 = srv.parse_log_progress(tq)
    assert hint2["source"] == "tqdm" and hint2["percent"] == 45.0 and hint2["eta_seconds"] == 80
    assert srv.parse_log_progress("plain log line") is None
    log = "[EOW] START 05_import_existing -> x\n[EOW] DONE 05_import_existing\n[EOW] START 10_kiwix_essentials -> y\n"
    assert srv.detect_actual_phase(log, "all") == "10_kiwix_essentials"
    assert srv.detect_actual_phase("", "all") == "all"
    assert srv.detect_actual_phase("", "90_verify") == "90_verify"
    old_hint = "[#abc 9GiB/10GiB(90%) CN:4 DL:1MiB ETA:10m]\n"
    new_log = old_hint + "START 20_survivor_library -> /logs/20.log\nplain line\n"
    seg = srv.progress_log_segment(new_log, "20_survivor_library")
    assert old_hint not in seg and "plain line" in seg
    assert srv.parse_log_progress(seg) is None
    assert srv.progress_log_segment("no marker", "20_survivor_library") == "no marker"
    now = 1000.0
    prog = srv.compute_progress("10_kiwix_essentials", 0, [[900.0, 0], [1000.0, 5 * 1024 ** 3]],
                                5 * 1024 ** 3, "", now)
    assert prog["source"] == "growth" and prog["percent"] > 0 and prog["bytes_per_sec"] > 0
    prog2 = srv.compute_progress("10_kiwix_essentials", 0, [], 5 * 1024 ** 3, line, now)
    assert prog2["source"] == "aria2" and prog2["percent"] == 27.0
    prog3 = srv.compute_progress("05_import_existing", 0, [[900.0, 0], [1000.0, 2048]], 2048, "", now)
    assert prog3["percent"] is None and prog3["bytes_done"] == 2048


def test_folder_stats_and_file_index(srv, tmp_path):
    root = srv.EOW_ROOT
    os.makedirs(os.path.join(root, "Books", "sub"), exist_ok=True)
    os.makedirs(os.path.join(root, "_state"), exist_ok=True)
    open(os.path.join(root, "Books", "b.pdf"), "wb").write(b"x" * 100)
    open(os.path.join(root, "Books", "sub", "a.txt"), "wb").write(b"hello")
    open(os.path.join(root, "root.txt"), "wb").write(b"r")
    open(os.path.join(root, "_state", "secret.txt"), "wb").write(b"s")
    stats = srv.folder_stats(max_age=0)
    assert stats["total_files"] == 2 and stats["total_bytes"] == 105
    folders = {f["name"]: f for f in stats["folders"]}
    assert folders["Books"]["files"] == 2 and folders["Books"]["bytes"] == 105
    # cached result
    open(os.path.join(root, "Books", "c.txt"), "wb").write(b"zz")
    assert srv.folder_stats(max_age=0)["total_files"] == 3
    res = srv.query_files()
    assert res["total_files"] == 4
    assert [f["path"] for f in res["files"]] == sorted([f["path"] for f in res["files"]], key=str.lower)
    res = srv.query_files(q="sub a")
    assert res["total"] == 1 and res["files"][0]["path"] == "Books/sub/a.txt"
    res = srv.query_files(folder="Books", sort="size", order="desc")
    assert res["files"][0]["size"] == 100 and res["total"] == 3
    res = srv.query_files(folder="(root)")
    assert res["total"] == 1 and res["files"][0]["path"] == "root.txt"
    res = srv.query_files(limit=2, offset=1)
    assert len(res["files"]) == 2 and res["offset"] == 1
    # state files are not listed
    assert all("_state" not in f["path"] for f in srv.build_file_index(force=True))


def test_file_http_endpoints_and_path_safety(srv, http):
    root = srv.EOW_ROOT
    os.makedirs(os.path.join(root, "Docs"), exist_ok=True)
    open(os.path.join(root, "Docs", "guide.pdf"), "wb").write(b"%PDF-1.4 test")
    open(os.path.join(root, "Docs", "page.html"), "wb").write(b"<script>alert(1)</script>")
    open(os.path.join(root, "_state", "ui_token.txt"), "w").write("secret")
    status, body, _ = http_call(http, "/api/files?q=guide")
    assert status == 200 and body["total"] == 1 and body["files"][0]["path"] == "Docs/guide.pdf"
    assert [f["name"] for f in body["folders"]] == ["Docs"]
    status, body, _ = http_call(http, "/api/files?offset=-1")
    assert status == 400
    status, body, _ = http_call(http, "/api/files?limit=abc")
    assert status == 400
    status, body, _ = http_call(http, "/api/files?folder=Docs&sort=size&order=desc")
    assert status == 200 and body["total"] == 2
    status, body, rh = http_call(http, "/api/file?path=Docs/guide.pdf")
    assert status == 200 and body == b"%PDF-1.4 test"
    assert rh["Content-Type"].startswith("application/pdf")
    assert rh["Content-Disposition"].startswith("inline;")
    status, body, rh = http_call(http, "/api/file?path=Docs/page.html")
    assert status == 200
    assert rh["Content-Type"] == "application/octet-stream"
    assert rh["Content-Disposition"].startswith("attachment;")
    for bad in ("../secret.txt", "/etc/passwd", "Docs/../../x", "_state/ui_token.txt", "", "C:\\Windows\\win.ini"):
        status, body, _ = http_call(http, "/api/file?path=" + bad)
        assert status in (400, 404), bad
        if bad in ("../secret.txt", "Docs/../../x", "_state/ui_token.txt", "", "C:\\Windows\\win.ini"):
            assert status == 400, bad
    status, body, _ = http_call(http, "/api/file?path=Docs/missing.pdf")
    assert status == 404
    status, body, _ = http_call(http, "/api/file?path=Docs/guide.pdf", token=None)
    assert status == 401


def test_kiwix_updates_and_cache(srv, http, monkeypatch):
    outdir = os.path.join(srv.EOW_ROOT, "Kiwix_ZIM")
    os.makedirs(outdir, exist_ok=True)
    open(os.path.join(outdir, "wikipedia_en_all_maxi_2025-01.zim"), "wb").write(b"old")
    open(os.path.join(outdir, "ifixit_en_all_2024-01.zim"), "wb").write(b"same")

    def fake_resolve():
        return {"entries": [
            {"prefix": "wikipedia_en_all_maxi", "directory": "wikipedia", "group": "big", "required": True,
             "name": "wikipedia_en_all_maxi_2025-12.zim", "url": "https://example.invalid/a.zim"},
            {"prefix": "ifixit_en_all", "directory": "ifixit", "group": "essentials", "required": True,
             "name": "ifixit_en_all_2024-01.zim", "url": "https://example.invalid/b.zim"},
            {"prefix": "wiktionary_en_all_nopic", "directory": "wiktionary", "group": "essentials", "required": True,
             "name": "wiktionary_en_all_nopic_2025-01.zim", "url": "https://example.invalid/c.zim"},
        ], "missing": []}

    calls = {"n": 0}

    def tracking_resolve():
        calls["n"] += 1
        return fake_resolve()

    monkeypatch.setattr(srv, "resolve_kiwix_latest", tracking_resolve)
    status, body, _ = http_call(http, "/api/kiwix/updates")
    assert status == 200 and calls["n"] == 1
    assert body["updates"] == 1 and body["missing"] == 1 and body["installed"] == 2
    by_prefix = {e["prefix"]: e for e in body["entries"]}
    assert by_prefix["wikipedia_en_all_maxi"]["update_available"] is True
    assert by_prefix["ifixit_en_all"]["update_available"] is False
    assert by_prefix["wiktionary_en_all_nopic"]["missing"] is True
    status, body, _ = http_call(http, "/api/kiwix/updates")
    assert calls["n"] == 1
    status, body, _ = http_call(http, "/api/kiwix/updates?refresh=1")
    assert calls["n"] == 2

    def boom():
        raise RuntimeError("offline")
    monkeypatch.setattr(srv, "resolve_kiwix_latest", boom)
    srv.KIWIX_CACHE["time"] = 0.0
    status, body, _ = http_call(http, "/api/kiwix/updates?refresh=1")
    assert status == 200 and "offline" in body["error"]


def test_kiwix_module_loader_and_url_status(srv, http, monkeypatch):
    monkeypatch.setattr(srv, "KIWIX_URL", "http://nas.local:8888")
    _ = srv.load_kiwix_module()
    assert hasattr(_, "resolve_latest")
    status, body, _ = http_call(http, "/api/status")
    assert body["kiwix_url"] == "http://nas.local:8888"


def test_log_endpoints(srv, http):
    logdir = srv.LOG_DIR
    open(os.path.join(logdir, "ui_test.log"), "w", encoding="utf-8").write("line1\nline2\n")
    status, body, _ = http_call(http, "/api/logs")
    assert status == 200 and body[0]["name"] == "ui_test.log"
    status, body, _ = http_call(http, "/api/log?file=ui_test.log")
    assert status == 200 and "line2" in body
    status, body, _ = http_call(http, "/api/log?file=../evil.log")
    assert status == 400
    status, body, _ = http_call(http, "/api/log?file=missing.log")
    assert status == 404


def test_start_job_passes_rate_limit(srv, monkeypatch):
    usage = collections.namedtuple("usage", "total used free")
    monkeypatch.setattr(srv.shutil, "disk_usage", lambda _p: usage(1000, 10, 2 * 1024 ** 4))
    srv.save_settings({"rate_limit": "2M"})
    envs = []

    class P:
        pid = 7
        def poll(self):
            return 0
        def wait(self):
            return 0
        def terminate(self):
            pass

    def fake_popen(cmd, **kwargs):
        envs.append(kwargs["env"])
        return P()

    monkeypatch.setattr(srv.subprocess, "Popen", fake_popen)
    res = srv.start_job("90_verify")
    assert res["pid"] == 7 and envs[0]["EOW_RATE_LIMIT"] == "2M"
    time.sleep(0.05)
    assert srv.JOB["returncode"] == 0
    assert os.path.isfile(srv.JOB_STATE_FILE)
