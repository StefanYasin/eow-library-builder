import io
import json
import urllib.error
import urllib.request

import publish_tos as pt
import pytest


class FakeResp:
    def __init__(self, payload=None, status=200):
        self.payload = payload
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        if self.payload is None:
            return b""
        if isinstance(self.payload, bytes):
            return self.payload
        return json.dumps(self.payload).encode("utf-8")


class FakeOpener:
    def __init__(self, handler):
        self.handler = handler
        self.requests = []

    def __call__(self, req, timeout=None):
        body = req.data
        item = {
            "method": req.get_method(), "url": req.full_url, "headers": dict(req.header_items()),
            "body": json.loads(body.decode("utf-8")) if body and req.headers.get("Content-type", "").startswith("application/json") else body,
        }
        self.requests.append(item)
        res = self.handler(item)
        if isinstance(res, Exception):
            raise res
        return FakeResp(res)


def _http_error(code, payload):
    return urllib.error.HTTPError("https://api.example/x", code, "err", {}, io.BytesIO(json.dumps(payload).encode()))


def test_api_error_parsing():
    def handler(req):
        return _http_error(409, {"code": 220601, "message": "not reviewing"})
    api = pt.Api("tok", base_url="https://api.example", opener=FakeOpener(handler))
    with pytest.raises(pt.ApiError) as e:
        api.get_app("app")
    assert e.value.status == 409 and e.value.code == 220601 and "not reviewing" in str(e.value)


def test_cmd_submit_happy_path_prints_and_confirms(capsys):
    app_uuid = "app-1"

    def handler(req):
        if req["method"] == "GET" and req["url"].endswith(f"/v1/apps/{app_uuid}"):
            return {"id": app_uuid, "platform": "x86_64"}
        if req["method"] == "POST" and req["url"].endswith(f"/v1/apps/{app_uuid}/versions"):
            assert req["body"]["tag"] == "1.2.0"
            assert req["body"]["browser_download_url"].endswith("stefanthepro-eow-library.tar.gz")
            return {"task_id": "task-1"}
        if req["url"].endswith("/versions/tasks/task-1") and req["method"] == "GET":
            handler.polls = getattr(handler, "polls", 0) + 1
            return {"all_status": 1 if handler.polls == 1 else 2}
        if req["url"].endswith("/versions/tasks/task-1/result"):
            return {"app_name": "EOW Library Builder", "version_number": "1.2.0", "platform": "x86_64",
                    "file_size": 12345, "file_hash": "abc", "category": ["Download"], "release_notes": "notes",
                    "icon": "data:image/svg+xml;base64,SECRETICON"}
        if req["url"].endswith("/versions/tasks/task-1/confirm"):
            return {"id": "ver-9", "version": "1.2.0", "status": 0}
        raise AssertionError(f"unexpected request {req['method']} {req['url']}")

    opener = FakeOpener(handler)
    api = pt.Api("tok", base_url="https://api.example", opener=opener)

    class Args:
        app = app_uuid
        tag = "1.2.0"
        url = "https://github.com/StefanYasin/eow-library-builder/releases/download/v1.2.0/stefanthepro-eow-library.tar.gz"
        comments = "Reviewer notes"
        attachment = None
        allow_mismatch = False
        dry_run = False
        poll_interval = 0

    assert pt.cmd_submit(api, Args()) == 0
    out = capsys.readouterr().out
    assert "task-1" in out and "Confirmed version 1.2.0 id=ver-9" in out
    assert "SECRETICON" not in out
    confirm = [r for r in opener.requests if r["url"].endswith("/confirm")]
    assert len(confirm) == 1 and confirm[0]["body"] == {"comments": "Reviewer notes"}
    confirm_request = opener.requests[-1]
    assert confirm_request["headers"].get("Authorization") == "Bearer tok"


def test_cmd_submit_mismatch_cancels_without_confirming(capsys):
    app_uuid = "app-1"

    def handler(req):
        if req["method"] == "GET" and req["url"].endswith(f"/v1/apps/{app_uuid}"):
            return {"id": app_uuid, "platform": "aarch64"}
        if req["method"] == "POST" and req["url"].endswith(f"/v1/apps/{app_uuid}/versions"):
            return {"task_id": "task-2"}
        if req["url"].endswith("/versions/tasks/task-2") and req["method"] == "GET":
            return {"all_status": 2}
        if req["url"].endswith("/versions/tasks/task-2/result"):
            return {"app_name": "EOW", "version_number": "9.9.9", "platform": "x86_64", "file_size": 1,
                    "file_hash": "x", "category": [], "release_notes": ""}
        if req["url"].endswith("/versions/tasks/task-2/cancel"):
            return None
        raise AssertionError(f"unexpected request {req['method']} {req['url']}")

    opener = FakeOpener(handler)
    api = pt.Api("tok", base_url="https://api.example", opener=opener)

    class Args:
        app = app_uuid
        tag = "1.2.0"
        url = "https://github.com/x/y/releases/download/v1.2.0/pkg.tar.gz"
        comments = ""
        attachment = None
        allow_mismatch = False
        dry_run = False
        poll_interval = 0

    assert pt.cmd_submit(api, Args()) == 1
    paths = [r["url"].rsplit("/v1", 1)[1] for r in opener.requests]
    assert any(p.endswith("/cancel") for p in paths)
    assert not any(p.endswith("/confirm") for p in paths)
    out = capsys.readouterr().out
    assert "Refusing to confirm" in out


def test_cmd_submit_failed_task_reports_step_advice(capsys):
    app_uuid = "app-1"

    def handler(req):
        if req["method"] == "GET" and req["url"].endswith(f"/v1/apps/{app_uuid}"):
            return {"id": app_uuid, "platform": "x86_64"}
        if req["method"] == "POST" and req["url"].endswith(f"/v1/apps/{app_uuid}/versions"):
            return {"task_id": "task-3"}
        if req["url"].endswith("/versions/tasks/task-3") and req["method"] == "GET":
            return {"all_status": 3, "steps": {"parse_step": {
                "invalid_config_ini": {"title": "Config", "status": 3, "message": "bad json", "advice": "fix config.ini"},
                "invalid_language_files": {"title": "Lang", "status": 2, "message": "", "advice": ""},
            }}}
        raise AssertionError(f"unexpected request {req['method']} {req['url']}")

    api = pt.Api("tok", base_url="https://api.example", opener=FakeOpener(handler))

    class Args:
        app = app_uuid
        tag = "1.2.0"
        url = "https://github.com/x/y/releases/download/v1.2.0/pkg.tar.gz"
        comments = ""
        attachment = None
        allow_mismatch = False
        dry_run = False
        poll_interval = 0

    assert pt.cmd_submit(api, Args()) == 1
    out = capsys.readouterr().out
    assert "bad json" in out and "fix config.ini" in out


def test_cmd_submit_hash_mismatch_cancels(capsys):
    app_uuid = "app-1"

    def handler(req):
        if req["method"] == "GET" and req["url"].endswith(f"/v1/apps/{app_uuid}"):
            return {"id": app_uuid, "platform": "x86_64"}
        if req["method"] == "POST" and req["url"].endswith(f"/v1/apps/{app_uuid}/versions"):
            return {"task_id": "task-h"}
        if req["url"].endswith("/versions/tasks/task-h") and req["method"] == "GET":
            return {"all_status": 2}
        if req["url"].endswith("/versions/tasks/task-h/result"):
            return {"app_name": "EOW", "version_number": "1.2.0", "platform": "x86_64", "file_size": 1,
                    "file_hash": "aaaa", "category": [], "release_notes": ""}
        if req["url"].endswith("/versions/tasks/task-h/cancel"):
            return None
        raise AssertionError(f"unexpected request {req['method']} {req['url']}")

    api = pt.Api("tok", base_url="https://api.example", opener=FakeOpener(handler))

    class Args:
        app = app_uuid
        tag = "1.2.0"
        url = "https://github.com/x/y/releases/download/v1.2.0/pkg.tar.gz"
        comments = ""
        attachment = None
        allow_mismatch = False
        dry_run = False
        poll_interval = 0
        sha256 = "bbbb"

    assert pt.cmd_submit(api, Args()) == 1
    out = capsys.readouterr().out
    assert "file_hash" in out and "Refusing to confirm" in out


def test_cmd_submit_rejects_long_comments_before_api_call():
    def handler(req):
        raise AssertionError("must not call API for overlong comments")

    api = pt.Api("tok", base_url="https://api.example", opener=FakeOpener(handler))

    class Args:
        app = "app"
        tag = "1.2.0"
        url = "https://github.com/x/y/releases/download/v1.2.0/pkg.tar.gz"
        comments = "x" * 501
        attachment = None
        allow_mismatch = False
        dry_run = False
        poll_interval = 0

    with pytest.raises(ValueError, match="500 characters"):
        pt.cmd_submit(api, Args())


def test_withdraw_checks_status_first():
    calls = []

    def handler(req):
        calls.append((req["method"], req["url"]))
        if req["method"] == "GET":
            return {"id": "v1", "status": 2}
        raise AssertionError("should not POST withdraw for published version")

    api = pt.Api("tok", base_url="https://api.example", opener=FakeOpener(handler))
    with pytest.raises(ValueError, match="withdraw requires"):
        api.withdraw("app", "v1", "superseded")
    assert len(calls) == 1 and calls[0][0] == "GET"

    calls.clear()

    def handler2(req):
        calls.append((req["method"], req["url"], req.get("method")))
        if req["method"] == "GET":
            return {"id": "v1", "status": 0}
        if req["method"] == "POST":
            assert req["body"] == {"comments": "superseded"}
            return {"message": "withdrawn"}
        raise AssertionError

    api2 = pt.Api("tok", base_url="https://api.example", opener=FakeOpener(handler2))
    assert api2.withdraw("app", "v1", "superseded") == {"message": "withdrawn"}


def test_upload_attachment_multipart(tmp_path):
    f = tmp_path / "notes.pdf"
    f.write_bytes(b"%PDF-1.4 hello")

    def handler(req):
        assert req["method"] == "POST" and req["url"].endswith("/attachments")
        ctype = req["headers"]["Content-type"]
        assert ctype.startswith("multipart/form-data; boundary=")
        assert b'filename="notes.pdf"' in req["body"] and b"%PDF-1.4 hello" in req["body"]
        return {"name": "notes.pdf", "url": "https://cdn.example/att/1"}

    api = pt.Api("tok", base_url="https://api.example", opener=FakeOpener(handler))
    res = api.upload_attachment("/v1/apps/a/versions/t/tasks/x/attachments", str(f))
    assert res == {"name": "notes.pdf", "url": "https://cdn.example/att/1"}
    bad = tmp_path / "evil.exe"
    bad.write_bytes(b"MZ")
    with pytest.raises(ValueError, match="unsupported attachment"):
        api.upload_attachment("/x", str(bad))


def test_status_output_and_json(capsys):
    app_uuid = "app-1"

    def handler(req):
        if req["url"].endswith(f"/v1/apps/{app_uuid}"):
            return {"name": "EOW Library Builder", "app_id": "stefanthepro-eow-library", "platform": "x86_64",
                    "status": 2, "current_version": "1.1.0"}
        if req["url"].endswith(f"/v1/apps/{app_uuid}/versions"):
            return [{"id": "v1", "version": "1.1.0", "status": 0, "created_at": 123}]
        if req["url"].endswith("/reviews"):
            return [{"node": "SubmitVersion", "comments": "awaiting review", "time": 124}]
        raise AssertionError(req["url"])

    api = pt.Api("tok", base_url="https://api.example", opener=FakeOpener(handler))

    class Args:
        app = app_uuid
        json = False

    assert pt.cmd_status(api, Args()) == 0
    out = capsys.readouterr().out
    assert "EOW Library Builder" in out and "1.1.0" in out and "Reviewing" in out and "awaiting review" in out
    Args.json = True
    assert pt.cmd_status(api, Args()) == 0
    parsed = json.loads(capsys.readouterr().out)
    assert parsed["versions"][0]["version"] == "1.1.0"


def test_main_requires_env_token(monkeypatch, capsys):
    monkeypatch.delenv("TDP_API_TOKEN", raising=False)
    rc = pt.main(["status"])
    assert rc == 2
    assert "TDP_API_TOKEN" in capsys.readouterr().err
    rc = pt.main(["submit", "--tag", "1.2.0", "--url", "https://example.com/x", "--dry-run"])
    assert rc == 2


def test_reviews_cancel_takedown_supplement(capsys):
    calls = []

    def handler(req):
        calls.append((req["method"], req["url"]))
        if req["method"] == "GET" and "/versions/v2" in req["url"] and "/reviews" not in req["url"]:
            return {"id": "v2", "status": 2}
        if req["method"] == "DELETE":
            return {"message": "taken down"}
        if req["url"].endswith("/reviews"):
            return [{"node": "VersionPublished"}]
        if req["url"].endswith("/supplement"):
            return {"message": "supplemented"}
        if req["url"].endswith("/cancel"):
            return None
        raise AssertionError(req["url"])

    api = pt.Api("tok", base_url="https://api.example", opener=FakeOpener(handler))

    class A:
        app = "app"
        version_id = "v2"
        task_id = "t1"
        comments = "reason"
        attachment = None
        json = False

    assert pt.cmd_takedown(api, A()) == 0
    assert "taken down" in capsys.readouterr().out
    with pytest.raises(ValueError):
        api.withdraw("app", "v2", "x")
    assert pt.cmd_reviews(api, A()) == 0
    assert "VersionPublished" in capsys.readouterr().out
    assert pt.cmd_supplement(api, A()) == 0
    assert "supplemented" in capsys.readouterr().out
    assert pt.cmd_cancel(api, A()) == 0
