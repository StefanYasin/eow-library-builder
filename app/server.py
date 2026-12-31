#!/usr/bin/env python3
"""EOW Library Builder - local web UI and job controller.

Pure Python standard library (no web framework) so the container stays light
and the app works completely offline.
"""
import importlib.util
import json
import mimetypes
import os
import re
import secrets
import shutil
import signal
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

APP_NAME = "EOW Library Builder"
APP_VERSION = "1.2.1"
EOW_ROOT = os.environ.get("EOW_ROOT", "/data/EOW-Library")
SCRIPTS_DIR = os.environ.get("EOW_SCRIPTS_DIR", "/scripts")
STATE_DIR = os.path.join(EOW_ROOT, "_state")
LOG_DIR = os.path.join(EOW_ROOT, "_logs")
HOST = os.environ.get("EOW_HOST", "0.0.0.0")
PORT = int(os.environ.get("EOW_PORT", "8080"))
WEBHOOK_URL = os.environ.get("EOW_WEBHOOK_URL", "").strip()
KIWIX_URL = os.environ.get("EOW_KIWIX_URL", "").strip().rstrip("/")
IMPORT_SOURCE = os.environ.get("EOW_IMPORT_SOURCE", "").strip()

os.makedirs(STATE_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

CUSTOM_URLS_FILE = os.path.join(STATE_DIR, "custom_urls.txt")
JOB_STATE_FILE = os.path.join(STATE_DIR, "job.json")
SETTINGS_FILE = os.path.join(STATE_DIR, "settings.json")
TOKEN_FILE = os.path.join(STATE_DIR, "ui_token.txt")

DEFAULT_SETTINGS = {
    "rate_limit": "",
    "schedule_enabled": False,
    "schedule_start": "23:00",
    "schedule_end": "07:00",
}
RATE_LIMIT_RE = re.compile(r"^(\d+(?:\.\d+)?)\s*([kKmMgG]?)$")
TIME_HHMM_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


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
    {"id": "05_import_existing", "title": "Import Existing Library",
     "desc": "Merge an existing offline library (USB drive or NAS share) from the read-only import mount before downloading. Existing files are kept and nothing is deleted. Set EOW_IMPORT_SOURCE (default /import).",
     "size": "depends on source", "group": "phase", "est_gb": 0},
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
    {"id": "40_official_pdfs", "title": "Official Guides, Manuals & Catalogs",
     "desc": "Government and public-interest guides plus curated catalog packs (FEMA/Ready.gov, Canadian Red Cross, WHO/MSF/ICRC, USGS and NRCan map references) listed in scripts/urls/official_pdfs.txt and scripts/urls/catalogs/.",
     "size": "~1-3 GB", "group": "phase", "est_gb": 2},
    {"id": "50_banned_declassified", "title": "Declassified & Censored Docs",
     "desc": "Public-domain declassified, banned, and historically censored documents listed in scripts/urls/banned_declassified.txt.",
     "size": "variable", "group": "phase", "est_gb": 2},
    {"id": "60_extras", "title": "Maps, Films, Software & Extras",
     "desc": "Maps, portable software, public-domain Prelinger films (scripts/urls/catalogs/films.txt), extra URLs, and your custom URL queue.",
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
MAX_FILE_PAGE = 200

JOB_LOCK = threading.RLock()
JOB = {
    "proc": None, "phase": None, "log": None, "started": None, "finished": None,
    "returncode": None, "force": False, "pending": False, "scheduled_for": None,
    "cancelled": False, "phase_actual": None, "phase_baseline_bytes": None,
    "phase_started": None, "samples": [],
}
SIZE_CACHE = {"time": 0.0, "data": None}
FILE_INDEX = {"time": 0.0, "data": None}
KIWIX_CACHE = {"time": 0.0, "data": None}
KIWIX_MODULES = {}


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


# ---------------------------------------------------------------------------
# Settings (bandwidth limit + off-peak schedule)
# ---------------------------------------------------------------------------

def _env_settings():
    s = dict(DEFAULT_SETTINGS)
    env_rate = os.environ.get("EOW_RATE_LIMIT", "").strip()
    if env_rate:
        try:
            s["rate_limit"] = normalize_rate_limit(env_rate)
        except ValueError:
            log_line(f"ignoring invalid EOW_RATE_LIMIT={env_rate!r}")
    env_sched = os.environ.get("EOW_SCHEDULE", "").strip()
    if env_sched and "-" in env_sched:
        start, end = [x.strip() for x in env_sched.split("-", 1)]
        if TIME_HHMM_RE.fullmatch(start) and TIME_HHMM_RE.fullmatch(end):
            s["schedule_enabled"] = True
            s["schedule_start"] = start
            s["schedule_end"] = end
        else:
            log_line(f"ignoring invalid EOW_SCHEDULE={env_sched!r}")
    return s


def normalize_rate_limit(value):
    value = (value or "").strip()
    if not value:
        return ""
    m = RATE_LIMIT_RE.fullmatch(value)
    if not m:
        raise ValueError("rate_limit must look like 500K, 5M or 1G")
    num, suffix = m.group(1), m.group(2).upper()
    if float(num) <= 0:
        return ""
    return f"{num}{suffix}"


def _validate_settings(data):
    out = dict(DEFAULT_SETTINGS)
    out["rate_limit"] = normalize_rate_limit(data.get("rate_limit", ""))
    out["schedule_enabled"] = bool(data.get("schedule_enabled", False))
    for key in ("schedule_start", "schedule_end"):
        val = str(data.get(key, DEFAULT_SETTINGS[key])).strip()
        if not TIME_HHMM_RE.fullmatch(val):
            raise ValueError(f"{key} must be HH:MM in 24-hour time")
        out[key] = val
    return out


def load_settings():
    data = _env_settings()
    if os.path.isfile(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, encoding="utf-8") as f:
                stored = json.load(f)
            if isinstance(stored, dict):
                merged = dict(data)
                merged.update(stored)
                data = _validate_settings(merged)
        except Exception as e:
            log_line(f"could not read settings file: {e}")
    return data


def save_settings(update):
    if not isinstance(update, dict):
        raise ValueError("settings payload must be an object")
    current = load_settings()
    merged = dict(current)
    merged.update(update)
    validated = _validate_settings(merged)
    tmp = SETTINGS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(validated, f, indent=2)
    os.replace(tmp, SETTINGS_FILE)
    return validated


def in_schedule_window(now=None, settings=None):
    settings = settings or load_settings()
    if not settings.get("schedule_enabled"):
        return True
    start, end = settings.get("schedule_start", "23:00"), settings.get("schedule_end", "07:00")
    if start == end:
        return True
    tm = time.localtime(now if now is not None else time.time())
    cur = tm.tm_hour * 60 + tm.tm_min
    sh, sm = [int(x) for x in start.split(":")]
    eh, em = [int(x) for x in end.split(":")]
    start_m, end_m = sh * 60 + sm, eh * 60 + em
    if start_m < end_m:
        return start_m <= cur < end_m
    return cur >= start_m or cur < end_m


def seconds_until_window(now=None, settings=None):
    settings = settings or load_settings()
    now = now if now is not None else time.time()
    if in_schedule_window(now, settings):
        return 0
    sh, sm = [int(x) for x in settings["schedule_start"].split(":")]
    tm = time.localtime(now)
    target = time.mktime((tm.tm_year, tm.tm_mon, tm.tm_mday, sh, sm, 0, 0, 0, -1))
    if target <= now:
        target += 86400
    return max(0, target - now)


# ---------------------------------------------------------------------------
# Library statistics
# ---------------------------------------------------------------------------

def folder_stats(max_age=30):
    now = time.time()
    if SIZE_CACHE["data"] is not None and now - SIZE_CACHE["time"] < max_age:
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
        for root, subdirs, files in os.walk(path, followlinks=False):
            subdirs[:] = [d for d in subdirs if not os.path.islink(os.path.join(root, d))]
            for f in files:
                p = os.path.join(root, f)
                try:
                    if os.path.islink(p):
                        continue
                    size += os.path.getsize(p)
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


# ---------------------------------------------------------------------------
# Job controller
# ---------------------------------------------------------------------------

def job_alive():
    proc = JOB.get("proc")
    return proc is not None and proc.poll() is None


def job_pending():
    return bool(JOB.get("pending"))


def job_active():
    return job_pending() or job_alive()


def _persist_job(extra=None):
    with JOB_LOCK:
        payload = {
            "phase": JOB.get("phase"), "pid": getattr(JOB.get("proc"), "pid", None),
            "log": JOB.get("log"), "started": JOB.get("started"),
            "finished": JOB.get("finished"), "returncode": JOB.get("returncode"),
            "force": JOB.get("force"), "pending": JOB.get("pending"),
            "scheduled_for": JOB.get("scheduled_for"),
        }
        if extra:
            payload.update(extra)
    try:
        with open(JOB_STATE_FILE, "w", encoding="utf-8") as jf:
            json.dump(payload, jf)
    except Exception:
        pass


def _preflight_space(phase, allow_low_space):
    try:
        free = shutil.disk_usage(EOW_ROOT).free
    except Exception:
        free = None
    if free is None:
        return
    free_gb = free / (1024 ** 3)
    need_gb = PHASE_EST.get(phase, 2)
    if free < 1.5 * 1024 ** 3:
        raise RuntimeError(f"Insufficient disk space: {free_gb:.1f} GB free (minimum 1.5 GB)")
    if free_gb < need_gb and not allow_low_space:
        raise RuntimeError(f"Low free space: {free_gb:.1f} GB free, estimated ~{need_gb} GB needed.")


def _launch_job_locked(phase, force, settings):
    """Start the phase subprocess. Caller must hold JOB_LOCK."""
    prune_logs()
    stamp = time.strftime("%Y%m%d_%H%M%S", time.gmtime())
    log_name = f"ui_{phase}_{stamp}.log"
    log_path = os.path.join(LOG_DIR, log_name)
    env = os.environ.copy()
    env["EOW_ROOT"] = EOW_ROOT
    if settings.get("rate_limit"):
        env["EOW_RATE_LIMIT"] = settings["rate_limit"]
    else:
        env.pop("EOW_RATE_LIMIT", None)
    if force:
        env["FORCE"] = "1"
    else:
        env.pop("FORCE", None)
    try:
        baseline = folder_stats(max_age=0)["total_bytes"]
    except Exception:
        baseline = 0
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
    started = time.time()
    JOB.update({
        "proc": proc, "phase": phase, "log": log_name, "started": started,
        "finished": None, "returncode": None, "force": force, "pending": False,
        "scheduled_for": None, "cancelled": False, "phase_actual": phase,
        "phase_baseline_bytes": baseline, "phase_started": started,
        "samples": [[started, baseline]],
    })
    _persist_job()
    log_line(f"started {phase} pid={proc.pid} force={force}")

    def waiter():
        rc = proc.wait()
        with JOB_LOCK:
            if JOB.get("proc") is proc:
                JOB["finished"] = time.time()
                JOB["returncode"] = rc
                JOB["pending"] = False
        _persist_job()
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
    return {"phase": phase, "log": log_name, "pid": proc.pid, "pending": False, "scheduled_for": None}


def _scheduled_waiter(phase, force, scheduled_for):
    while True:
        time.sleep(1.0)
        with JOB_LOCK:
            if not (JOB.get("pending") and JOB.get("phase") == phase and JOB.get("scheduled_for") == scheduled_for):
                return
        settings = load_settings()
        now = time.time()
        if (not settings.get("schedule_enabled")) or in_schedule_window(now, settings) or now >= scheduled_for:
            with JOB_LOCK:
                if not (JOB.get("pending") and JOB.get("phase") == phase and JOB.get("scheduled_for") == scheduled_for):
                    return
                if job_alive():
                    return
                try:
                    _launch_job_locked(phase, force, settings)
                except Exception as e:
                    JOB["pending"] = False
                    JOB["scheduled_for"] = None
                    JOB["finished"] = time.time()
                    JOB["returncode"] = 1
                    JOB["error"] = str(e)
                    log_line(f"scheduled job failed to start: {e}")
                    _persist_job()
            return


def start_job(phase, force=False, allow_low_space=False):
    if phase not in PHASE_IDS and phase not in BATCHES:
        raise ValueError("unknown phase")
    with JOB_LOCK:
        if job_alive() or job_pending():
            raise RuntimeError(f"a job is already running: {JOB.get('phase')}")
        _preflight_space(phase, allow_low_space)
        settings = load_settings()
        now = time.time()
        if settings.get("schedule_enabled") and not in_schedule_window(now, settings):
            scheduled_for = now + seconds_until_window(now, settings)
            JOB.update({
                "proc": None, "phase": phase, "log": None, "started": now,
                "finished": None, "returncode": None, "force": force, "pending": True,
                "scheduled_for": scheduled_for, "cancelled": False, "phase_actual": phase,
                "phase_baseline_bytes": None, "phase_started": None, "samples": [],
            })
            _persist_job()
            log_line(f"scheduled {phase} until {time.strftime('%Y-%m-%dT%H:%M:%S%z', time.localtime(scheduled_for))}")
            threading.Thread(target=_scheduled_waiter, args=(phase, force, scheduled_for), daemon=True).start()
            return {"phase": phase, "log": None, "pid": None, "pending": True, "scheduled_for": scheduled_for}
        return _launch_job_locked(phase, force, settings)


def stop_job():
    with JOB_LOCK:
        if JOB.get("pending"):
            JOB["pending"] = False
            JOB["cancelled"] = True
            JOB["finished"] = time.time()
            JOB["scheduled_for"] = None
            _persist_job()
            log_line(f"cancelled scheduled job {JOB.get('phase')}")
            return True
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


# ---------------------------------------------------------------------------
# Progress estimation
# ---------------------------------------------------------------------------

_SIZE_UNITS = {
    "": 1, "B": 1, "K": 1024, "KB": 1000, "KIB": 1024, "M": 1024 ** 2, "MB": 1000 ** 2,
    "MIB": 1024 ** 2, "G": 1024 ** 3, "GB": 1000 ** 3, "GIB": 1024 ** 3,
    "T": 1024 ** 4, "TB": 1000 ** 4, "TIB": 1024 ** 4,
}
_ARIA2_RE = re.compile(
    r"\[#\w+\s+([\d.]+)([KMGT]?i?B)/([\d.]+)([KMGT]?i?B)\((\d+)%\)"
    r"(?:\s+CN:\d+\s+DL:([\d.]+)([KMGT]?i?B))?(?:\s+ETA:([0-9hms]+))?"
)
_TQDM_RE = re.compile(
    r"(\d{1,3})%\|[^|]*\|\s*([\d.]+)\s*((?:[KMGT](?:i?B)?|i?B))/([\d.]+)\s*((?:[KMGT](?:i?B)?|i?B))"
    r"(?:\s*\[[^\]<]*<([0-9:]+),\s*([\d.]+)\s*((?:[KMGT](?:i?B)?|i?B))/s\])?"
)


def parse_size(num, unit):
    try:
        return float(num) * _SIZE_UNITS.get((unit or "").upper(), 1)
    except (TypeError, ValueError):
        return None


def parse_eta_text(text):
    if not text:
        return None
    total = 0
    found = False
    for value, unit in re.findall(r"(\d+)([hms])", text):
        found = True
        total += int(value) * {"h": 3600, "m": 60, "s": 1}[unit]
    if found:
        return total
    if re.fullmatch(r"\d+:\d{1,2}(?::\d{1,2})?", text):
        parts = [int(x) for x in text.split(":")]
        while len(parts) < 3:
            parts.insert(0, 0)
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    return None


def parse_log_progress(log_tail):
    """Find the last machine-readable progress hint (aria2 summary or tqdm bar)."""
    text = log_tail or ""
    matches = list(_ARIA2_RE.finditer(text))
    if matches:
        m = matches[-1]
        total = parse_size(m.group(3), m.group(4))
        done = parse_size(m.group(1), m.group(2))
        rate = parse_size(m.group(6), m.group(7)) if m.group(6) else None
        eta = parse_eta_text(m.group(8)) if m.group(8) else None
        return {"source": "aria2", "percent": float(m.group(5)), "bytes_done": int(done) if done is not None else None,
                "bytes_expected": int(total) if total is not None else None,
                "rate_bps": rate, "eta_seconds": eta}
    tq = list(_TQDM_RE.finditer(text))
    if tq:
        m = tq[-1]
        total = parse_size(m.group(4), m.group(5))
        done = parse_size(m.group(2), m.group(3))
        rate = parse_size(m.group(7), m.group(8)) if m.group(7) else None
        eta = parse_eta_text(m.group(6)) if m.group(6) else None
        return {"source": "tqdm", "percent": float(m.group(1)),
                "bytes_done": int(done) if done is not None else None,
                "bytes_expected": int(total) if total is not None else None,
                "rate_bps": rate, "eta_seconds": eta}
    return None


def detect_actual_phase(log_tail, top_phase):
    if top_phase not in BATCHES:
        return top_phase
    actual = top_phase
    for kind, name in re.findall(r"\b(START|DONE|FAILED) ((?:05|10|11|20|30|40|50|60|90)_[A-Za-z0-9_]+)", log_tail or ""):
        if kind == "START":
            actual = name
    return actual if actual in PHASE_IDS else top_phase


def progress_log_segment(log_tail, actual_phase):
    """Use only log output after the current phase's START marker so stale hints
    from an earlier phase in the same batch are never shown as current progress."""
    text = log_tail or ""
    marker = f"START {actual_phase} ->"
    idx = text.rfind(marker)
    if idx >= 0:
        return text[idx + len(marker):]
    return text


def compute_progress(actual_phase, baseline_bytes, samples, total_bytes, log_tail, now):
    hint = parse_log_progress(log_tail)
    growth = max(0, int(total_bytes) - int(baseline_bytes or 0))
    rate = None
    if len(samples) >= 2:
        recent = [s for s in samples if now - s[0] <= 90]
        if len(recent) < 2:
            recent = samples[-2:]
        t0, b0 = recent[0]
        t1, b1 = recent[-1]
        if t1 > t0:
            rate = max(0.0, (b1 - b0) / (t1 - t0))
    est_gb = PHASE_EST.get(actual_phase, 0) or 0
    expected = int(est_gb * 1e9) if est_gb else 0
    if hint and hint.get("percent") is not None:
        percent = min(100.0, max(0.0, float(hint["percent"])))
        bytes_done = hint.get("bytes_done")
        bytes_expected = hint.get("bytes_expected")
        if hint.get("rate_bps") is not None:
            rate = hint["rate_bps"]
        eta = hint.get("eta_seconds")
        if eta is None and bytes_expected and bytes_done is not None and rate and rate > 0 and bytes_expected > bytes_done:
            eta = int((bytes_expected - bytes_done) / rate)
        return {"phase": actual_phase, "percent": round(percent, 1), "bytes_done": bytes_done,
                "bytes_expected": bytes_expected, "bytes_per_sec": rate, "eta_seconds": eta, "source": hint["source"]}
    if expected > 0:
        percent = min(99.0, growth / expected * 100.0)
        eta = None
        if rate and rate > 0 and expected > growth:
            eta = int((expected - growth) / rate)
        return {"phase": actual_phase, "percent": round(percent, 1), "bytes_done": growth,
                "bytes_expected": expected, "bytes_per_sec": rate, "eta_seconds": eta, "source": "growth"}
    return {"phase": actual_phase, "percent": None, "bytes_done": growth, "bytes_expected": None,
            "bytes_per_sec": rate, "eta_seconds": None, "source": "growth"}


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
    with JOB_LOCK:
        alive = job_alive()
        pending = bool(JOB.get("pending"))
        job = {
            "running": alive, "pending": pending, "phase": JOB.get("phase"),
            "phase_actual": JOB.get("phase_actual"), "log": JOB.get("log"),
            "force": JOB.get("force"), "started": JOB.get("started"),
            "finished": JOB.get("finished"), "returncode": JOB.get("returncode"),
            "scheduled_for": JOB.get("scheduled_for"), "cancelled": bool(JOB.get("cancelled")),
            "progress": None,
        }
        top_phase = JOB.get("phase")
    try:
        du = shutil.disk_usage(EOW_ROOT)
        disk = {"total": du.total, "used": du.used, "free": du.free}
    except Exception:
        disk = None
    stats = folder_stats(max_age=5 if alive else 30)
    active_log = job["log"] if (alive or pending) and job.get("log") else None
    if not active_log:
        logs = list_logs()
        active_log = logs[0]["name"] if logs else None
    log_tail = tail_file(os.path.join(LOG_DIR, active_log), 200) if active_log else ""
    if alive:
        actual = detect_actual_phase(log_tail, top_phase)
        now = time.time()
        with JOB_LOCK:
            if job_alive():
                if JOB.get("phase_actual") != actual:
                    JOB["phase_actual"] = actual
                    JOB["phase_baseline_bytes"] = stats["total_bytes"]
                    JOB["phase_started"] = now
                    JOB["samples"] = []
                samples = JOB.setdefault("samples", [])
                if not samples or now - samples[-1][0] >= 2:
                    samples.append([now, stats["total_bytes"]])
                if len(samples) > 90:
                    del samples[:-90]
                baseline = JOB.get("phase_baseline_bytes")
                if baseline is None:
                    baseline = stats["total_bytes"]
                job["progress"] = compute_progress(actual, baseline, list(samples), stats["total_bytes"],
                                                   progress_log_segment(log_tail, actual), now)
                job["phase_actual"] = actual
    settings = load_settings()
    return {
        "app": APP_NAME, "version": APP_VERSION, "root": EOW_ROOT,
        "now": time.time(), "disk": disk, "job": job, "phases": phases,
        "batches": BATCHES, "folders": stats["folders"],
        "total_bytes": stats["total_bytes"], "total_files": stats["total_files"],
        "logs": list_logs(), "active_log": active_log, "log_tail": log_tail,
        "auth_required": bool(AUTH_TOKEN), "custom_urls": read_custom_urls(),
        "phase_estimates": PHASE_EST, "settings": settings,
        "schedule_active": in_schedule_window(time.time(), settings) if settings.get("schedule_enabled") else True,
        "kiwix_url": KIWIX_URL, "import_source": IMPORT_SOURCE,
    }


# ---------------------------------------------------------------------------
# File browser / index
# ---------------------------------------------------------------------------

def build_file_index(force=False):
    now = time.time()
    if not force and FILE_INDEX["data"] is not None and now - FILE_INDEX["time"] < 60:
        return FILE_INDEX["data"]
    files = []
    try:
        entries = sorted(os.listdir(EOW_ROOT))
    except Exception:
        entries = []
    for name in entries:
        if name in ("_logs", "_state"):
            continue
        top = os.path.join(EOW_ROOT, name)
        if os.path.islink(top):
            continue
        if os.path.isfile(top):
            try:
                st = os.stat(top)
                files.append({"path": name, "size": st.st_size, "mtime": st.st_mtime, "folder": ""})
            except OSError:
                pass
            continue
        if not os.path.isdir(top):
            continue
        for root, subdirs, names in os.walk(top, followlinks=False):
            subdirs[:] = [d for d in subdirs if not os.path.islink(os.path.join(root, d))]
            for fname in names:
                p = os.path.join(root, fname)
                try:
                    if os.path.islink(p) or not os.path.isfile(p):
                        continue
                    st = os.stat(p)
                except OSError:
                    continue
                rel = os.path.relpath(p, EOW_ROOT).replace(os.sep, "/")
                files.append({"path": rel, "size": st.st_size, "mtime": st.st_mtime, "folder": name})
    files.sort(key=lambda f: f["path"].lower())
    FILE_INDEX["data"] = files
    FILE_INDEX["time"] = now
    return files


def query_files(q="", folder="", offset=0, limit=100, sort="path", order="asc", refresh=False):
    files = build_file_index(force=refresh)
    folder_counts = {}
    total_bytes = 0
    for f in files:
        key = f["folder"] or "(root)"
        folder_counts[key] = folder_counts.get(key, 0) + 1
        total_bytes += f["size"]
    selected = files
    folder = (folder or "").strip().strip("/")
    if folder:
        if folder == "(root)":
            selected = [f for f in files if not f["folder"]]
        else:
            selected = [f for f in files if f["folder"] == folder]
    query = (q or "").strip().lower()
    if query:
        tokens = query.split()
        selected = [f for f in selected if all(tok in f["path"].lower() for tok in tokens)]
    sort = sort if sort in ("path", "size", "mtime") else "path"
    reverse = order == "desc"
    if sort == "path":
        selected = sorted(selected, key=lambda f: f["path"].lower(), reverse=reverse)
    else:
        selected = sorted(selected, key=lambda f: (f[sort], f["path"].lower()), reverse=reverse)
    total = len(selected)
    offset = max(0, int(offset or 0))
    limit = max(1, min(MAX_FILE_PAGE, int(limit or 100)))
    page = selected[offset:offset + limit]
    return {
        "files": page, "total": total, "offset": offset, "limit": limit,
        "total_files": len(files), "total_bytes": total_bytes,
        "folders": [{"name": k, "files": v} for k, v in sorted(folder_counts.items())],
    }


def resolve_library_file(rel):
    rel = (rel or "").replace("\\", "/").strip()
    if not rel or "\x00" in rel:
        raise ValueError("invalid path")
    if rel.startswith("/") or re.match(r"^[A-Za-z]:", rel):
        raise ValueError("invalid path")
    parts = [p for p in rel.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        raise ValueError("invalid path")
    if parts[0] in ("_state", "_logs"):
        raise ValueError("invalid path")
    root_real = os.path.realpath(EOW_ROOT)
    cand = os.path.realpath(os.path.join(root_real, *parts))
    if os.path.commonpath([root_real, cand]) != root_real:
        raise ValueError("invalid path")
    for blocked in (STATE_DIR, LOG_DIR):
        b = os.path.realpath(blocked)
        if cand == b or cand.startswith(b + os.sep):
            raise ValueError("invalid path")
    if cand == root_real or not os.path.isfile(cand):
        raise FileNotFoundError(rel)
    return cand


SAFE_INLINE_TYPES = {
    ".pdf": "application/pdf",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/plain; charset=utf-8",
    ".csv": "text/plain; charset=utf-8",
    ".json": "text/plain; charset=utf-8",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".webp": "image/webp",
}


# ---------------------------------------------------------------------------
# Kiwix update watcher
# ---------------------------------------------------------------------------

def load_kiwix_module():
    path = os.path.abspath(os.path.join(SCRIPTS_DIR, "kiwix_resolve.py"))
    mod = KIWIX_MODULES.get(path)
    if mod is None:
        spec = importlib.util.spec_from_file_location("eow_kiwix_resolve", path)
        if spec is None or spec.loader is None:
            raise RuntimeError("cannot load kiwix_resolve.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        KIWIX_MODULES[path] = mod
    return mod


def resolve_kiwix_latest():
    mod = load_kiwix_module()
    return mod.resolve_latest(group="all", timeout=15)


def kiwix_updates(refresh=False):
    now = time.time()
    if not refresh and KIWIX_CACHE["data"] is not None and now - KIWIX_CACHE["time"] < 3600:
        return KIWIX_CACHE["data"]
    outdir = os.path.join(EOW_ROOT, "Kiwix_ZIM")
    try:
        local_names = [n for n in os.listdir(outdir) if n.lower().endswith(".zim")] if os.path.isdir(outdir) else []
    except OSError:
        local_names = []
    try:
        resolved = resolve_kiwix_latest()
    except Exception as e:
        return {"error": str(e), "checked_at": now, "entries": [], "installed": len(local_names),
                "updates": 0, "missing": 0, "missing_required": []}
    entries = []
    for item in resolved.get("entries", []):
        prefix = item["prefix"]
        matches = sorted(n for n in local_names if n.startswith(prefix))
        installed = matches[-1] if matches else None
        size = None
        if installed:
            try:
                size = os.path.getsize(os.path.join(outdir, installed))
            except OSError:
                size = None
        latest = item["name"]
        entries.append({
            "prefix": prefix, "group": item.get("group"), "directory": item.get("directory"),
            "required": bool(item.get("required")), "latest": latest, "url": item.get("url"),
            "installed": installed, "installed_size": size, "missing": installed is None,
            "update_available": bool(installed and installed != latest),
        })
    data = {
        "checked_at": now, "entries": entries, "missing_required": resolved.get("missing", []),
        "installed": len(local_names),
        "updates": sum(1 for e in entries if e["update_available"]),
        "missing": sum(1 for e in entries if e["missing"]),
    }
    KIWIX_CACHE["data"] = data
    KIWIX_CACHE["time"] = now
    return data


# ---------------------------------------------------------------------------
# HTTP layer
# ---------------------------------------------------------------------------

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
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def _send_file(self, path, rel):
        ext = os.path.splitext(path)[1].lower()
        if ext in SAFE_INLINE_TYPES:
            ctype = SAFE_INLINE_TYPES[ext]
            disposition = "inline"
        else:
            ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
            if ctype in ("text/html", "application/xhtml+xml", "image/svg+xml", "application/javascript", "text/javascript") or ext in (".html", ".htm", ".svg", ".js", ".xml"):
                ctype = "application/octet-stream"
            disposition = "attachment"
        fname = os.path.basename(path)
        ascii_name = re.sub(r'[^A-Za-z0-9_.\- ]', "_", fname) or "download"
        quoted = urllib.parse.quote(fname)
        size = os.path.getsize(path)
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(size))
        self.send_header("Content-Disposition", f'{disposition}; filename="{ascii_name}"; filename*=UTF-8\'\'{quoted}')
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            with open(path, "rb") as f:
                shutil.copyfileobj(f, self.wfile, 64 * 1024)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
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
            data = json.loads(self.rfile.read(n).decode("utf-8"))
            return data if isinstance(data, dict) else {}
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
        if path == "/api/settings":
            settings = load_settings()
            return self._send(200, {"settings": settings, "schedule_active": in_schedule_window(time.time(), settings),
                                    "rate_limit": settings["rate_limit"]})
        if path == "/api/files":
            qs = parse_qs(parsed.query)
            try:
                offset = int((qs.get("offset") or ["0"])[0])
                limit = int((qs.get("limit") or ["100"])[0])
            except ValueError:
                return self._send(400, {"error": "offset and limit must be integers"})
            if offset < 0 or limit < 1:
                return self._send(400, {"error": "invalid offset or limit"})
            return self._send(200, query_files(
                q=(qs.get("q") or [""])[0], folder=(qs.get("folder") or [""])[0],
                offset=offset, limit=limit, sort=(qs.get("sort") or ["path"])[0],
                order=(qs.get("order") or ["asc"])[0], refresh=(qs.get("refresh") or ["0"])[0] in ("1", "true"),
            ))
        if path == "/api/file":
            qs = parse_qs(parsed.query)
            rel = (qs.get("path") or [""])[0]
            try:
                resolved = resolve_library_file(rel)
            except ValueError:
                return self._send(400, {"error": "invalid path"})
            except FileNotFoundError:
                return self._send(404, {"error": "file not found"})
            return self._send_file(resolved, rel)
        if path == "/api/kiwix/updates":
            qs = parse_qs(parsed.query)
            refresh = (qs.get("refresh") or ["0"])[0] in ("1", "true")
            return self._send(200, kiwix_updates(refresh=refresh))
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
                code = "low_space" if ("Low free space" in str(e) or "Insufficient disk space" in str(e)) else "busy"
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
        if path == "/api/settings":
            body = self._json_body()
            try:
                saved = save_settings(body)
                return self._send(200, {"ok": True, "settings": saved,
                                        "schedule_active": in_schedule_window(time.time(), saved)})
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
