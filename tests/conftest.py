import copy
import os
import pathlib
import sys
import tempfile
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
for p in (ROOT / "app", ROOT / "scripts", ROOT / "tools", ROOT / "tests", ROOT / "packaging"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

_IMPORT_TMP = tempfile.mkdtemp(prefix="eow-import-")
os.environ["EOW_ROOT"] = _IMPORT_TMP
os.environ["EOW_SCRIPTS_DIR"] = str(ROOT / "scripts")
os.environ["EOW_AUTH_TOKEN"] = "test-token"
os.environ.pop("EOW_AUTH_DISABLED", None)
os.environ.pop("EOW_RATE_LIMIT", None)
os.environ.pop("EOW_SCHEDULE", None)
os.environ.pop("EOW_IMPORT_SOURCE", None)
os.environ["EOW_KIWIX_URL"] = ""

import server  # noqa: E402

JOB_DEFAULTS = {
    "proc": None, "phase": None, "log": None, "started": None, "finished": None,
    "returncode": None, "force": False, "pending": False, "scheduled_for": None,
    "cancelled": False, "phase_actual": None, "phase_baseline_bytes": None,
    "phase_started": None, "samples": [],
}


@pytest.fixture
def srv(tmp_path, monkeypatch):
    root = tmp_path / "library"
    state = root / "_state"
    logs = root / "_logs"
    state.mkdir(parents=True)
    logs.mkdir(parents=True)
    monkeypatch.setattr(server, "EOW_ROOT", str(root))
    monkeypatch.setattr(server, "SCRIPTS_DIR", str(ROOT / "scripts"))
    monkeypatch.setattr(server, "STATE_DIR", str(state))
    monkeypatch.setattr(server, "LOG_DIR", str(logs))
    monkeypatch.setattr(server, "CUSTOM_URLS_FILE", str(state / "custom_urls.txt"))
    monkeypatch.setattr(server, "JOB_STATE_FILE", str(state / "job.json"))
    monkeypatch.setattr(server, "SETTINGS_FILE", str(state / "settings.json"))
    monkeypatch.setattr(server, "TOKEN_FILE", str(state / "ui_token.txt"))
    monkeypatch.setattr(server, "AUTH_TOKEN", "test-token")
    monkeypatch.setattr(server, "TOKEN_WAS_GENERATED", False)
    monkeypatch.setattr(server, "WEBHOOK_URL", "")
    monkeypatch.setattr(server, "KIWIX_URL", "")
    monkeypatch.setattr(server, "IMPORT_SOURCE", "")
    monkeypatch.setattr(server, "SIZE_CACHE", {"time": 0.0, "data": None})
    monkeypatch.setattr(server, "FILE_INDEX", {"time": 0.0, "data": None})
    monkeypatch.setattr(server, "KIWIX_CACHE", {"time": 0.0, "data": None})
    monkeypatch.setattr(server, "KIWIX_MODULES", {})
    monkeypatch.setattr(server, "JOB", copy.deepcopy(JOB_DEFAULTS))
    monkeypatch.setattr(server, "JOB_LOCK", threading.RLock())
    monkeypatch.delenv("EOW_RATE_LIMIT", raising=False)
    monkeypatch.delenv("EOW_SCHEDULE", raising=False)
    yield server


@pytest.fixture
def http(srv):
    httpd = srv.ThreadingHTTPServer(("127.0.0.1", 0), srv.Handler)
    httpd.daemon_threads = True
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    yield base
    httpd.shutdown()
    httpd.server_close()
