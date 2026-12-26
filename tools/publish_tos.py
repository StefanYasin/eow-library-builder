#!/usr/bin/env python3
"""TerraMaster Developer Platform Agent API helper for EOW Library Builder.

Uses only the Python standard library. The API token is read from the
TDP_API_TOKEN environment variable and is never written to disk.

Examples:
  TDP_API_TOKEN=... python tools/publish_tos.py status
  TDP_API_TOKEN=... python tools/publish_tos.py submit --tag 1.2.0 \
      --url https://github.com/StefanYasin/eow-library-builder/releases/download/v1.2.0/stefanthepro-eow-library.tar.gz \
      --comments "Release notes for reviewers"
  TDP_API_TOKEN=... python tools/publish_tos.py reviews --version-id <uuid>
  TDP_API_TOKEN=... python tools/publish_tos.py withdraw --version-id <uuid> --comments "Superseded by 1.2.0"
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid

DEFAULT_BASE_URL = "https://api-developer.terra-master.com"
DEFAULT_APP_UUID = "1cd915cf-09ed-48d8-b45c-8e8bbb1244a1"
USER_AGENT = "eow-publish-tos/1.2.0"
VERSION_STATUS = {
    0: "Reviewing", 1: "Pending publish", 2: "Published", 3: "Rejected", 4: "Withdrawn",
    5: "Takedown pending", 6: "Taken down", 7: "Force-taken-down", 8: "Awaiting materials",
}
TASK_STATUS = {0: "waiting", 1: "checking", 2: "passed", 3: "failed"}
ATTACHMENT_EXTS = {
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".csv", ".md",
    ".zip", ".7z", ".rar", ".tar", ".gz", ".tgz",
}


class ApiError(RuntimeError):
    def __init__(self, status, code=None, message="", body=None):
        self.status = status
        self.code = code
        self.message = message or f"HTTP {status}"
        self.body = body
        super().__init__(self.message)

    def __str__(self):
        prefix = f"API error {self.status}"
        if self.code is not None:
            prefix += f"/{self.code}"
        return f"{prefix}: {self.message}"


class Api:
    def __init__(self, token, base_url=DEFAULT_BASE_URL, timeout=60, opener=None):
        if not token:
            raise ValueError("TDP_API_TOKEN is required")
        self.token = token
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.opener = opener or urllib.request.urlopen

    def request(self, method, path, json_body=None, data=None, headers=None):
        hdrs = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        if json_body is not None:
            data = json.dumps(json_body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
        if headers:
            hdrs.update(headers)
        req = urllib.request.Request(self.base_url + path, data=data, headers=hdrs, method=method)
        try:
            with self.opener(req, timeout=self.timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as e:
            raw = e.read() if hasattr(e, "read") else b""
            code, message = None, str(getattr(e, "reason", "") or e)
            try:
                parsed = json.loads(raw.decode("utf-8", "replace"))
                if isinstance(parsed, dict):
                    code = parsed.get("code")
                    message = parsed.get("message") or parsed.get("error") or message
            except Exception:
                pass
            raise ApiError(getattr(e, "code", 0) or 0, code, message,
                           raw.decode("utf-8", "replace") if raw else None) from e
        except urllib.error.URLError as e:
            raise ApiError(0, None, f"network error: {e.reason}") from e
        if not raw:
            return None
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return raw.decode("utf-8", "replace")

    # -- Apps & versions ---------------------------------------------------
    def get_app(self, app_uuid):
        return self.request("GET", f"/v1/apps/{app_uuid}")

    def list_versions(self, app_uuid):
        return self.request("GET", f"/v1/apps/{app_uuid}/versions")

    def get_version(self, app_uuid, version_id):
        return self.request("GET", f"/v1/apps/{app_uuid}/versions/{version_id}")

    def get_reviews(self, app_uuid, version_id):
        return self.request("GET", f"/v1/apps/{app_uuid}/versions/{version_id}/reviews")

    def withdraw(self, app_uuid, version_id, comments):
        version = self.get_version(app_uuid, version_id)
        status = version.get("status")
        if status not in (0, 1, 8):
            raise ValueError(f"withdraw requires status 0, 1 or 8 (currently {status}: {VERSION_STATUS.get(status, 'unknown')})")
        return self.request("POST", f"/v1/apps/{app_uuid}/versions/{version_id}/withdraw",
                            json_body={"comments": comments})

    def takedown(self, app_uuid, version_id, comments):
        version = self.get_version(app_uuid, version_id)
        if version.get("status") != 2:
            raise ValueError("takedown requires a published version (status 2)")
        return self.request("DELETE", f"/v1/apps/{app_uuid}/versions/{version_id}", json_body={"comments": comments})

    def upload_attachment(self, upload_path, file_path):
        ext = os.path.splitext(file_path)[1].lower()
        if ext not in ATTACHMENT_EXTS and not file_path.lower().endswith(".tar.gz"):
            raise ValueError(f"unsupported attachment extension: {ext}")
        with open(file_path, "rb") as f:
            data = f.read()
        if len(data) > 10 * 1024 * 1024:
            raise ValueError("attachment exceeds 10 MiB limit")
        boundary = "----eow" + uuid.uuid4().hex
        filename = os.path.basename(file_path)
        ctype = "application/pdf" if ext == ".pdf" else "application/octet-stream"
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            f"Content-Type: {ctype}\r\n\r\n"
        ).encode("utf-8") + data + f"\r\n--{boundary}--\r\n".encode("utf-8")
        return self.request("POST", upload_path, data=body,
                            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})

    def supplement(self, app_uuid, version_id, comments="", attachment_path=None):
        body = {}
        if comments:
            body["comments"] = comments
        if attachment_path:
            att = self.upload_attachment(f"/v1/apps/{app_uuid}/versions/{version_id}/attachments", attachment_path)
            body["attachment"] = {"name": att["name"], "url": att["url"]}
        if not body:
            raise ValueError("provide --comments and/or --attachment")
        return self.request("POST", f"/v1/apps/{app_uuid}/versions/{version_id}/supplement", json_body=body)

    # -- Version creation task --------------------------------------------
    def create_task(self, app_uuid, tag, download_url):
        return self.request("POST", f"/v1/apps/{app_uuid}/versions",
                            json_body={"tag": tag, "browser_download_url": download_url})

    def get_task(self, app_uuid, task_id):
        return self.request("GET", f"/v1/apps/{app_uuid}/versions/tasks/{task_id}")

    def get_task_result(self, app_uuid, task_id):
        return self.request("GET", f"/v1/apps/{app_uuid}/versions/tasks/{task_id}/result")

    def confirm_task(self, app_uuid, task_id, body=None):
        return self.request("POST", f"/v1/apps/{app_uuid}/versions/tasks/{task_id}/confirm", json_body=body or {})

    def cancel_task(self, app_uuid, task_id):
        return self.request("POST", f"/v1/apps/{app_uuid}/versions/tasks/{task_id}/cancel", json_body={})


def _print_task_failure(task):
    print("Task failed:")
    for stage_key, stage in (task.get("steps") or {}).items():
        for step_key, step in stage.items():
            if isinstance(step, dict) and step.get("status") == 3:
                print(f"  [{stage_key}/{step_key}] {step.get('message', '')}")
                if step.get("advice"):
                    print(f"    advice: {step['advice']}")
    failed = [s for stage in (task.get("steps") or {}).values() for s in stage.values()
              if isinstance(s, dict) and s.get("status") == 3]
    if not failed:
        print("  No individual step reported failure (platform task fault); retry may succeed.")


def _poll_task(api, app_uuid, task_id, interval=2.0, max_wait=900.0, sleep=time.sleep):
    deadline = time.time() + max_wait
    last = None
    while True:
        task = api.get_task(app_uuid, task_id)
        status = task.get("all_status")
        if status != last:
            print(f"Task {task_id}: {TASK_STATUS.get(status, status)}")
            last = status
        if status in (2, 3):
            return task
        if time.time() > deadline:
            raise TimeoutError(f"task {task_id} did not finish within {max_wait:.0f}s")
        sleep(interval)


def cmd_status(api, args):
    app = api.get_app(args.app)
    versions = api.list_versions(args.app)
    if args.json:
        print(json.dumps({"app": app, "versions": versions}, indent=2))
        return 0
    print(f"{app.get('name')} ({app.get('app_id')}) [{app.get('platform')}] status={app.get('status')} current={app.get('current_version')}")
    if not versions:
        print("  (no versions)")
        return 0
    for v in versions:
        st = v.get("status")
        print(f"  {v.get('version'):<10} {VERSION_STATUS.get(st, st):<18} id={v.get('id')} created={v.get('created_at')}")
        try:
            reviews = api.get_reviews(args.app, v.get("id"))
        except ApiError:
            reviews = []
        if isinstance(reviews, dict):
            reviews = [reviews]
        if reviews:
            last = reviews[-1] if isinstance(reviews, list) else reviews
            comments = (last.get("comments") or "").replace("\n", " ")
            if len(comments) > 140:
                comments = comments[:137] + "..."
            print(f"      latest node: {last.get('node')} time={last.get('time')} {comments}")
    return 0


def cmd_reviews(api, args):
    reviews = api.get_reviews(args.app, args.version_id)
    print(json.dumps(reviews, indent=2))
    return 0


def cmd_submit(api, args):
    if not args.tag or not args.url:
        raise ValueError("--tag and --url are required")
    if args.comments and len(args.comments) > 500:
        raise ValueError(f"--comments must be at most 500 characters (got {len(args.comments)})")
    if args.dry_run:
        print(f"DRY RUN: would submit tag={args.tag} url={args.url} app={args.app}")
        return 0
    app = api.get_app(args.app)
    task = api.create_task(args.app, args.tag, args.url)
    task_id = task.get("task_id")
    if not task_id:
        raise ApiError(0, None, f"no task_id returned: {task}")
    print(f"Created validation task {task_id}")
    status = _poll_task(api, args.app, task_id, interval=args.poll_interval)
    if status.get("all_status") == 3:
        _print_task_failure(status)
        return 1
    result = api.get_task_result(args.app, task_id)
    summary_fields = ["app_name", "version_number", "platform", "file_size", "file_hash", "category", "release_notes"]
    print("Package parse result:")
    for field in summary_fields:
        print(f"  {field}: {result.get(field)}")
    expected_version = args.tag[1:] if args.tag.startswith("v") else args.tag
    problems = []
    if result.get("version_number") != expected_version:
        problems.append(f"version_number {result.get('version_number')!r} != tag {expected_version!r}")
    if result.get("platform") != app.get("platform"):
        problems.append(f"platform {result.get('platform')!r} != app platform {app.get('platform')!r}")
    expected_sha = getattr(args, "sha256", None)
    if expected_sha and str(result.get("file_hash", "")).lower() != expected_sha.strip().lower():
        problems.append(f"file_hash {result.get('file_hash')!r} != expected {expected_sha!r}")
    if problems and not args.allow_mismatch:
        print("Refusing to confirm: " + "; ".join(problems))
        api.cancel_task(args.app, task_id)
        print(f"Cancelled task {task_id}.")
        return 1
    attachment = None
    if args.attachment:
        att = api.upload_attachment(f"/v1/apps/{args.app}/versions/tasks/{task_id}/attachments", args.attachment)
        attachment = {"name": att["name"], "url": att["url"]}
        print(f"Uploaded attachment: {att.get('name')}")
    confirm_body = {}
    if args.comments:
        if len(args.comments) > 500:
            raise ValueError("--comments must be at most 500 characters")
        confirm_body["comments"] = args.comments
    if attachment:
        confirm_body["attachment"] = attachment
    version = api.confirm_task(args.app, task_id, confirm_body)
    print(f"Confirmed version {version.get('version')} id={version.get('id')} status={VERSION_STATUS.get(version.get('status'), version.get('status'))}")
    return 0


def cmd_withdraw(api, args):
    if not args.comments:
        raise ValueError("--comments is required")
    res = api.withdraw(args.app, args.version_id, args.comments)
    print(json.dumps(res or {"ok": True}))
    return 0


def cmd_supplement(api, args):
    res = api.supplement(args.app, args.version_id, args.comments or "", args.attachment)
    print(json.dumps(res or {"ok": True}))
    return 0


def cmd_cancel(api, args):
    res = api.cancel_task(args.app, args.task_id)
    print(json.dumps(res or {"ok": True}))
    return 0


def cmd_takedown(api, args):
    if not args.comments:
        raise ValueError("--comments is required")
    res = api.takedown(args.app, args.version_id, args.comments)
    print(json.dumps(res or {"ok": True}))
    return 0


def build_parser():
    ap = argparse.ArgumentParser(description="TerraMaster TDP Agent API helper for EOW Library Builder")
    ap.add_argument("--app", default=os.environ.get("TDP_APP_UUID", DEFAULT_APP_UUID),
                    help="App entity UUID (default: env TDP_APP_UUID or EOW app UUID)")
    ap.add_argument("--base-url", default=os.environ.get("TDP_BASE_URL", DEFAULT_BASE_URL))
    ap.add_argument("--timeout", type=float, default=60.0)
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("status", help="show app and version review status")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("submit", help="validate, parse-check and confirm a new version")
    p.add_argument("--tag", required=True)
    p.add_argument("--url", required=True, help="direct https URL of the package asset on the app repo host")
    p.add_argument("--comments", default="", help="submission note for reviewers (max 500 chars)")
    p.add_argument("--attachment", default=None, help="optional supporting document to attach")
    p.add_argument("--poll-interval", type=float, default=2.0)
    p.add_argument("--sha256", default=None, help="expected SHA-256 of the package bytes (from the .sha256 asset)")
    p.add_argument("--allow-mismatch", action="store_true", help="confirm even if parsed version/platform/hash looks wrong")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_submit)

    p = sub.add_parser("reviews", help="show review timeline JSON for a version")
    p.add_argument("--version-id", required=True)
    p.set_defaults(func=cmd_reviews)

    p = sub.add_parser("withdraw", help="withdraw a reviewing / pending / suspended version")
    p.add_argument("--version-id", required=True)
    p.add_argument("--comments", required=True)
    p.set_defaults(func=cmd_withdraw)

    p = sub.add_parser("supplement", help="supplement materials for a suspended review (status 8)")
    p.add_argument("--version-id", required=True)
    p.add_argument("--comments", default="")
    p.add_argument("--attachment", default=None)
    p.set_defaults(func=cmd_supplement)

    p = sub.add_parser("cancel", help="cancel an unconfirmed validation task")
    p.add_argument("--task-id", required=True)
    p.set_defaults(func=cmd_cancel)

    p = sub.add_parser("takedown", help="request takedown of a published version")
    p.add_argument("--version-id", required=True)
    p.add_argument("--comments", required=True)
    p.set_defaults(func=cmd_takedown)
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    token = os.environ.get("TDP_API_TOKEN", "").strip()
    if not token:
        print("error: set TDP_API_TOKEN in the environment (never pass tokens on the command line)", file=sys.stderr)
        return 2
    api = Api(token, base_url=args.base_url, timeout=args.timeout)
    try:
        return args.func(api, args)
    except (ApiError, ValueError, TimeoutError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
