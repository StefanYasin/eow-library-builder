#!/usr/bin/env python3
"""EOW Library Builder - local web UI and job controller.

Pure Python standard library (no web framework) so the container stays light
and the app works completely offline.
"""
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

APP_NAME = "EOW Library Builder"
APP_VERSION = "1.1.0"
EOW_ROOT = os.environ.get("EOW_ROOT", "/data/EOW-Library")
SCRIPTS_DIR = os.environ.get("EOW_SCRIPTS_DIR", "/scripts")
STATE_DIR = os.path.join(EOW_ROOT, "_state")
LOG_DIR = os.path.join(EOW_ROOT, "_logs")
HOST = os.environ.get("EOW_HOST", "0.0.0.0")
PORT = int(os.environ.get("EOW_PORT", "8080"))
WEBHOOK_URL = os.environ.get("EOW_WEBHOOK_URL", "").strip()

os.makedirs(STATE_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

CUSTOM_URLS_FILE = os.path.join(STATE_DIR, "custom_urls.txt")
JOB_STATE_FILE = os.path.join(STATE_DIR, "job.json")
TOKEN_FILE = os.path.join(STATE_DIR, "ui_token.txt")


def _load_auth_token():
    env_tok = os.environ.get("EOW_AUTH_TOKEN", "").strip()
    if env_tok:
        return env_tok, False
    if os.environ.get("EOW_AUTH_DISABLED", "").strip() == "1":
        return None, False
    try:
        if os.path.isfile(TOKEN_FILE):
            t = open(TOKEN_FILE, encoding="utf-8").read().strip()
            if t:
                return t, False
    except Exception:
        pass
    tok = secrets.token_urlsafe(24)
    try:
        with open(TOKEN_FILE, "w", encoding="utf-8") as f:
            f.write(tok + "\n")
        try:
            os.chmod(TOKEN_FILE, 0o600)
        except Exception:
            pass
    except Exception:
        pass
    return tok, True


AUTH_TOKEN, TOKEN_WAS_GENERATED = _load_auth_token()

PHASES = [
    {"id": "10_kiwix_essentials", "title": "Core Offline References",
     "desc": "WikiMed, iFixit, Wiktionary, Wikisource, Wikibooks, Wikivoyage, Appropedia, MDWiki, and 15 Stack Exchange knowledge packs.",
     "size": "~45-55 GB", "group": "phase", "est_gb": 55},
    {"id": "11_kiwix_wikipedia_maxi", "title": "Wikipedia English Maxi",
     "desc": "The complete English Wikipedia with images, offline and searchable.",
     "size": "~119 GB", "group": "phase", "est_gb": 125},
    {"id": "20_survivor_library", "title": "Survivor Library Archive",
     "desc": "The full Survivor Library PDF collection from Hugging Face: thousands of historical practical and technical books.",
     "size": "~209 GB", "group": "phase", "est_gb": 215},
    {"id": "30_archive_org", "title": "Archive.org Collections",
     "desc": "CD3WD appropriate-technology set and any additional Internet Archive items listed in scripts/urls/archive_items.txt.",
     "size": "~26 GB", "group": "phase", "est_gb": 30},
    {"id": "40_official_pdfs", "title": "Official Guides & Manuals",
     "desc": "Government and public-interest guides listed in scripts/urls/official_pdfs.txt.",
     "size": "variable", "group": "phase", "est_gb": 2},
    {"id": "50_banned_declassified", "title": "Declassified & Censored Docs",
     "desc": "Public-domain declassified, banned, and historically censored documents listed in scripts/urls/banned_declassified.txt.",
     "size": "variable", "group": "phase", "est_gb": 2},
    {"id": "60_extras", "title": "Maps, Software & Extras",
     "desc": "Maps, portable software, and custom URLs you add below.",
     "size": "variable", "group": "phase", "est_gb": 2},
    {"id": "90_verify", "title": "Verify & Manifest",
     "desc": "Generate a complete file manifest, print disk usage, and optionally compute SHA-256 checksums (set HASH=1).",
     "size": "-", "group": "verify", "est_gb": 1},
]
PHASE_IDS = {p["id"] for p in PHASES}
PHASE_EST = {p["id"]: p["est_gb"] for p in PHASES}
BATCHES = {
    "all": {"title": "Run Standard Batch", "desc": "All phases except the 119 GB Wikipedia maxi.", "size": "~310-350 GB", "est_gb": 325},
    "everything": {"title": "Run Everything", "desc": "All phases including Wikipedia maxi.", "size": "~430-470 GB", "est_gb": 450},
}
PHASE_EST.update({k: v["est_gb"] for k, v in BATCHES.items()})
MAX_LOG_FILES = 80

JOB_LOCK = threading.Lock()
JOB = {"proc": None, "phase": None, "log": None, "started": None, "finished": None, "returncode": None, "force": False}
SIZE_CACHE = {"time": 0.0, "data": None}


def log_line(msg):
    print(f"[eow] {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {msg}", flush=True)


def read_marker(phase):
    p = os.path.join(STATE_DIR, phase + ".done")
    if os.path.isfile(p):
        try:
            return open(p, encoding="utf-8").read().strip()
        except Exception:
            return "done"
    return None


def folder_stats():
    now = time.time()
    if SIZE_CACHE["data"] is not None and now - SIZE_CACHE["time"] < 30:
        return SIZE_CACHE["data"]
    out_dirs = []
    total_bytes = 0
    total_files = 0
    try:
        entries = sorted(os.listdir(EOW_ROOT))
    except Exception:
        entries = []
    for name in entries:
        path = os.path.join(EOW_ROOT, name)
        if not os.path.isdir(path) or name in ("_logs", "_state") or os.path.islink(path):
            continue
        size = 0
        count = 0
        for root, _subdirs, files in os.walk(path, followlinks=False):
            for f in files:
                try:
                    size += os.path.getsize(os.path.join(root, f))
                    count += 1
                except OSError:
                    pass
        out_dirs.append({"name": name, "bytes": size, "files": count})
        total_bytes += size
        total_files += count
    data = {"folders": out_dirs, "total_bytes": total_bytes, "total_files": total_files}
    SIZE_CACHE["data"] = data
    SIZE_CACHE["time"] = now
    return data


def prune_logs():
    try:
        names = [n for n in os.listdir(LOG_DIR) if n.endswith(".log")]
        files = sorted(((os.path.getmtime(os.path.join(LOG_DIR, n)), n) for n in names), reverse=True)
        for _mt, n in files[MAX_LOG_FILES:]:
            try:
                os.remove(os.path.join(LOG_DIR, n))
            except OSError:
                pass
    except Exception:
        pass


def read_custom_urls():
    if not os.path.isfile(CUSTOM_URLS_FILE):
        return []
    out = []
    try:
        for line in open(CUSTOM_URLS_FILE, encoding="utf-8", errors="replace"):
            line = line.strip()
            if not line or line.startswith("#") or "|" not in line:
                continue
            rel, url = line.split("|", 1)
            out.append({"path": rel.strip(), "url": url.strip()})
    except Exception:
        pass
    return out


def add_custom_url(url, filename=None):
    url = (url or "").strip()
    if not re.match(r"^https?://", url, re.I):
        raise ValueError("URL must start with http:// or https://")
    if len(url) > 2000:
        raise ValueError("URL is too long")
    if filename:
        rel = filename.strip().replace("\\", "/")
    else:
        rel = os.path.basename(urlparse(url).path) or "download.bin"
    rel = rel.lstrip("/")
    if not rel or ".." in rel.split("/") or not re.fullmatch(r"[A-Za-z0-9_./ ()\-]+", rel):
        raise ValueError("Invalid filename")
    if not rel.startswith("Extras/Custom/"):
        rel = "Extras/Custom/" + rel
    rel = rel[:180]
    entries = read_custom_urls()
    if any(e["url"] == url for e in entries) and any(e["path"] == rel for e in entries):
        return {"path": rel, "url": url, "duplicate": True}
    with open(CUSTOM_URLS_FILE, "a", encoding="utf-8") as f:
        f.write(f"{rel}|{url}\n")
    return {"path": rel, "url": url, "duplicate": False}


def job_alive():
    proc = JOB.get("proc")
    return proc is not None and proc.poll() is None


def start_job(phase, force=False, allow_low_space=False):
    if phase not in PHASE_IDS and phase not in BATCHES:
        raise ValueError("unknown phase")
    with JOB_LOCK:
        if job_alive():
            raise RuntimeError(f"a job is already running: {JOB['phase']}")
        try:
            free = shutil.disk_usage(EOW_ROOT).free
        except Exception:
            free = None
        if free is not None:
            free_gb = free / (1024 ** 3)
            need_gb = PHASE_EST.get(phase, 2)
            if free < 1.5 * 1024 ** 3:
                raise RuntimeError(f"Insufficient disk space: {free_gb:.1f} GB free (minimum 1.5 GB)")
            if free_gb < need_gb and not allow_low_space:
                raise RuntimeError(f"Low free space: {free_gb:.1f} GB free, estimated ~{need_gb} GB needed.")
        prune_logs()
        stamp = time.strftime("%Y%m%d_%H%M%S", time.gmtime())
        log_name = f"ui_{phase}_{stamp}.log"
        log_path = os.path.join(LOG_DIR, log_name)
        env = os.environ.copy()
        env["EOW_ROOT"] = EOW_ROOT
        if force:
            env["FORCE"] = "1"
        else:
            env.pop("FORCE", None)
        out = open(log_path, "ab")
        out.write(f"[EOW UI] starting phase={phase} force={force} at {stamp} UTC\n".encode())
        out.flush()
        cmd = ["bash", os.path.join(SCRIPTS_DIR, "run_phase.sh"), phase]
        try:
            proc = subprocess.Popen(
                cmd, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                env=env, cwd=EOW_ROOT, start_new_session=(os.name == "posix"))
        finally:
            try:
                out.close()
            except Exception:
                pass
        JOB.update({"proc": proc, "phase": phase, "log": log_name, "started": time.time(),
                    "finished": None, "returncode": None, "force": force})
        try:
            with open(JOB_STATE_FILE, "w", encoding="utf-8") as jf:
                json.dump({"phase": phase, "pid": proc.pid, "log": log_name, "started": JOB["started"], "force": force}, jf)
        except Exception:
            pass
        log_line(f"started {phase} pid={proc.pid} force={force}")

        def waiter():
            rc = proc.wait()
            with JOB_LOCK:
                if JOB.get("proc") is proc:
                    JOB["finished"] = time.time()
                    JOB["returncode"] = rc
            try:
                with open(JOB_STATE_FILE, "w", encoding="utf-8") as jf:
                    json.dump({"phase": phase, "pid": proc.pid, "log": log_name, "started": JOB.get("started"),
                               "finished": JOB.get("finished"), "returncode": rc, "force": force}, jf)
            except Exception:
                pass
            if WEBHOOK_URL:
                try:
                    payload = json.dumps({"app": APP_NAME, "version": APP_VERSION, "phase": phase,
                                          "returncode": rc, "log": log_name, "finished": time.time()}).encode()
                    req = urllib.request.Request(WEBHOOK_URL, data=payload,
                                                 headers={"Content-Type": "application/json", "User-Agent": "eow-library-builder"})
                    urllib.request.urlopen(req, timeout=15).read()
                except Exception as e:
                    log_line(f"webhook failed: {e}")
            log_line(f"finished {phase} rc={rc}")
        threading.Thread(target=waiter, daemon=True).start()
        return {"phase": phase, "log": log_name, "pid": proc.pid}


def stop_job():
    with JOB_LOCK:
        proc = JOB.get("proc")
        if proc is None or proc.poll() is not None:
            return False
        try:
            if os.name == "posix":
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            else:
                proc.terminate()
        except Exception:
            try:
                proc.terminate()
            except Exception:
                pass
    return True


def tail_file(path, lines=160):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            data = f.readlines()
        return "".join(data[-lines:])
    except Exception as e:
        return f"(cannot read log: {e})"


def list_logs():
    out = []
    try:
        names = [n for n in os.listdir(LOG_DIR) if n.endswith(".log")]
    except Exception:
        names = []
    files = []
    for n in names:
        p = os.path.join(LOG_DIR, n)
        try:
            st = os.stat(p)
            files.append((st.st_mtime, n, st.st_size))
        except OSError:
            pass
    for mtime, n, size in sorted(files, reverse=True)[:50]:
        out.append({"name": n, "size": size, "mtime": mtime})
    return out


def status_payload():
    phases = []
    for p in PHASES:
        item = dict(p)
        item["done_at"] = read_marker(p["id"])
        phases.append(item)
    alive = job_alive()
    job = {
        "running": alive,
        "phase": JOB.get("phase"),
        "log": JOB.get("log"),
        "force": JOB.get("force"),
        "started": JOB.get("started"),
        "finished": JOB.get("finished"),
        "returncode": JOB.get("returncode"),
    }
    try:
        du = shutil.disk_usage(EOW_ROOT)
        disk = {"total": du.total, "used": du.used, "free": du.free}
    except Exception:
        disk = None
    stats = folder_stats()
    active_log = job["log"] if job["running"] and job.get("log") else None
    if not active_log:
        logs = list_logs()
        active_log = logs[0]["name"] if logs else None
    log_tail = tail_file(os.path.join(LOG_DIR, active_log), 120) if active_log else ""
    return {
        "app": APP_NAME, "version": APP_VERSION, "root": EOW_ROOT,
        "now": time.time(), "disk": disk, "job": job, "phases": phases,
        "batches": BATCHES, "folders": stats["folders"],
        "total_bytes": stats["total_bytes"], "total_files": stats["total_files"],
        "logs": list_logs(), "active_log": active_log, "log_tail": log_tail,
        "auth_required": bool(AUTH_TOKEN), "custom_urls": read_custom_urls(),
        "phase_estimates": PHASE_EST,
    }


INDEX_HTML = None
STATIC_INDEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "index.html")


def get_index_html():
    global INDEX_HTML
    if INDEX_HTML is None:
        with open(STATIC_INDEX, "r", encoding="utf-8") as f:
            INDEX_HTML = f.read().encode("utf-8")
    return INDEX_HTML


class Handler(BaseHTTPRequestHandler):
    server_version = "EOWLibraryBuilder/" + APP_VERSION

    def log_message(self, fmt, *args):
        return

    def _send(self, code, body, content_type="application/json; charset=utf-8", extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        if extra:
            for k, v in extra.items():
                self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except BrokenPipeError:
            pass

    def _authorized(self):
        if not AUTH_TOKEN:
            return True
        token = self.headers.get("X-EOW-Token", "")
        if not token:
            qs = parse_qs(urlparse(self.path).query)
            token = (qs.get("token") or [""])[0]
        return secrets.compare_digest(token or "", AUTH_TOKEN)

    def _post_allowed(self):
        if self.headers.get("X-Requested-With") != "EOW-UI":
            return False
        origin = self.headers.get("Origin")
        if origin:
            if urlparse(origin).netloc != self.headers.get("Host", ""):
                return False
        return True

    def _json_body(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            n = 0
        if n <= 0 or n > 100000:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return {}

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path in ("/", "/index.html"):
            return self._send(200, get_index_html(), "text/html; charset=utf-8")
        if path == "/health":
            return self._send(200, {"ok": True, "app": APP_NAME, "version": APP_VERSION})
        if path.startswith("/api/"):
            if not self._authorized():
                return self._send(401, {"error": "auth required", "auth_required": True},
                                  extra={"WWW-Authenticate": 'Token realm="EOW"'})
        if path == "/api/status":
            try:
                return self._send(200, status_payload())
            except Exception as e:
                return self._send(500, {"error": str(e)})
        if path == "/api/log":
            qs = parse_qs(parsed.query)
            name = (qs.get("file") or [""])[0]
            if not re.fullmatch(r"[A-Za-z0-9_.\-]+\.log", name or ""):
                return self._send(400, {"error": "invalid log name"})
            p = os.path.join(LOG_DIR, name)
            if not os.path.isfile(p):
                return self._send(404, {"error": "log not found"})
            return self._send(200, tail_file(p, 400), "text/plain; charset=utf-8")
        if path == "/api/logs":
            return self._send(200, list_logs())
        if path == "/api/urls":
            return self._send(200, {"urls": read_custom_urls()})
        if path == "/favicon.ico":
            return self._send(204, b"", "image/x-icon")
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if not self._authorized():
            return self._send(401, {"error": "auth required", "auth_required": True})
        if not self._post_allowed():
            return self._send(403, {"error": "forbidden"})
        if path == "/api/run":
            body = self._json_body()
            phase = str(body.get("phase", ""))
            force = bool(body.get("force", False))
            allow_low = bool(body.get("allow_low_space", False))
            try:
                res = start_job(phase, force=force, allow_low_space=allow_low)
                return self._send(200, {"ok": True, **res})
            except ValueError as e:
                return self._send(400, {"error": str(e)})
            except RuntimeError as e:
                code = "low_space" if "Low free space" in str(e) else "busy"
                return self._send(409, {"error": str(e), "code": code})
            except Exception as e:
                return self._send(500, {"error": str(e)})
        if path == "/api/stop":
            stopped = stop_job()
            return self._send(200, {"ok": True, "stopped": stopped})
        if path == "/api/urls":
            body = self._json_body()
            try:
                res = add_custom_url(body.get("url", ""), body.get("filename", ""))
                return self._send(200, {"ok": True, **res})
            except ValueError as e:
                return self._send(400, {"error": str(e)})
        return self._send(404, {"error": "not found"})


def main():
    if TOKEN_WAS_GENERATED:
        log_line(f"generated dashboard access token (also saved in {TOKEN_FILE}): {AUTH_TOKEN}")
    elif AUTH_TOKEN:
        log_line("dashboard auth enabled via EOW_AUTH_TOKEN")
    else:
        log_line("WARNING: dashboard auth disabled (EOW_AUTH_DISABLED=1)")
    log_line(f"{APP_NAME} v{APP_VERSION} listening on {HOST}:{PORT} root={EOW_ROOT}")
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    server.daemon_threads = True
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
