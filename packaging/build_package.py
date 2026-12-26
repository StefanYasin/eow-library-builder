#!/usr/bin/env python3
"""Build the TerraMaster TOS 7 Docker app package.

Output: dist/stefanthepro-eow-library.tar.gz containing exactly:
  config.ini
  stefanthepro-eow-library.lang
  stefanthepro-eow-library.svg
  docker-compose.yml
Also writes .sha256 and a JSON validation summary.
"""
import hashlib
import io
import json
import os
import re
import sys
import tarfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "packaging")
DIST = os.path.join(ROOT, "dist")
APP_ID = "stefanthepro-eow-library"
FILES = ["config.ini", f"{APP_ID}.lang", f"{APP_ID}.svg", "docker-compose.yml"]


def lf_bytes(path):
    data = open(path, "rb").read()
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def validate():
    errors = []
    cfg = json.loads(lf_bytes(os.path.join(PKG, "config.ini")).decode("utf-8"))
    for field in ["id", "icon", "publisher", "exec", "version", "help", "category", "platform",
                  "application_type", "user", "depend", "compose_project", "path", "open_path"]:
        if field not in cfg or cfg[field] in ("", None, []):
            errors.append(f"config.ini missing/empty field: {field}")
    if cfg.get("id") != APP_ID:
        errors.append("config.ini id mismatch")
    if cfg.get("icon") != f"/images/icons/{APP_ID}.svg":
        errors.append("config.ini icon path must be /images/icons/<id>.svg")
    if len(cfg.get("category", [])) > 3:
        errors.append("too many categories")
    if cfg.get("application_type") != "docker":
        errors.append("application_type must be docker")
    if "DockerEngine" not in cfg.get("depend", []):
        errors.append("depend must include DockerEngine")
    if cfg.get("open_path") is not True:
        errors.append("open_path must be true for Docker UI apps")
    if not cfg.get("path", "").startswith("http://${ip}:"):
        errors.append("path must use http://${ip}:<port>")
    # language checks
    lang = lf_bytes(os.path.join(PKG, f"{APP_ID}.lang")).decode("utf-8")
    tags = re.findall(r"^\[([a-z]{2}-[a-z]{2})\]\s*$", lang, re.M)
    required = ["zh-cn", "zh-hk", "en-us", "ko-kr", "ja-jp", "de-de", "fr-fr", "it-it", "es-es",
                "hu-hu", "pl-pl", "tr-tr", "ru-ru", "pt-pt", "cs-cz", "da-dk", "nl-nl", "nb-no",
                "sv-se", "el-gr", "ro-ro", "th-th", "vi-vn", "id-id", "ar-sa", "he-il"]
    if tags != required:
        errors.append(f"language tags mismatch/order: got {len(tags)}: {tags}")
    for tag in required:
        m = re.search(r"^\[" + re.escape(tag) + r"\]\s*$(.*?)(?=^\[|\Z)", lang, re.M | re.S)
        sec = m.group(1) if m else ""
        for fld in ("name", "auth", "descript"):
            mm = re.search(r"^\s*" + fld + r"\s*=\s*\"(.*)\"\s*$", sec, re.M)
            if not mm or not mm.group(1).strip():
                errors.append(f"lang [{tag}] missing/empty {fld}")
    # icon checks
    svg = os.path.join(PKG, f"{APP_ID}.svg")
    if not svg.endswith(".svg") or os.path.getsize(svg) > 50 * 1024:
        errors.append("icon must be SVG <= 50 KB")
    if b"viewBox" not in open(svg, "rb").read():
        errors.append("icon missing viewBox")
    # compose checks (basic)
    dc = lf_bytes(os.path.join(PKG, "docker-compose.yml")).decode("utf-8")
    for needle in [f"container_name: {APP_ID}", f"/Volume1/DockerAppData/{APP_ID}/data:/data",
                   "restart: unless-stopped", "healthcheck:", "user: \"1000:1000\"",
                   "x-app-meta:", "port: 8787"]:
        if needle not in dc:
            errors.append(f"docker-compose missing: {needle}")
    if re.search(r":latest\b", dc):
        errors.append("docker-compose must not use :latest")
    want_img = f"ghcr.io/stefanyasin/eow-library-builder:{cfg.get('version')}"
    if f"image: {want_img}" not in dc:
        errors.append(f"docker-compose image tag must match config version: {want_img}")
    return errors, cfg


def build():
    os.makedirs(DIST, exist_ok=True)
    out_path = os.path.join(DIST, f"{APP_ID}.tar.gz")
    with tarfile.open(out_path, "w:gz", format=tarfile.GNU_FORMAT) as tf:
        for name in FILES:
            data = lf_bytes(os.path.join(PKG, name))
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o644
            info.mtime = 1766707200  # fixed timestamp for reproducible builds
            tf.addfile(info, io.BytesIO(data))
    sha = hashlib.sha256(open(out_path, "rb").read()).hexdigest()
    open(out_path + ".sha256", "w", encoding="utf-8").write(f"{sha}  {APP_ID}.tar.gz\n")
    print(f"Built {out_path} ({os.path.getsize(out_path)} bytes) sha256={sha}")
    return out_path


if __name__ == "__main__":
    errs, cfg = validate()
    if errs:
        print("VALIDATION FAILED:")
        for e in errs:
            print(" -", e)
        sys.exit(1)
    build()
    print("Validation OK. Version:", cfg.get("version"), "Platform:", cfg.get("platform"))
