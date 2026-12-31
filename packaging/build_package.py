#!/usr/bin/env python3
"""Build the TerraMaster TOS 7 Docker app package.

Output: dist/<app_id>.tar.gz containing exactly:
  config.ini
  <app_id>.lang
  <app_id>.svg
  docker-compose.yml
Also writes .sha256 and a JSON validation summary.

Examples:
  python3 packaging/build_package.py
  python3 packaging/build_package.py --platform aarch64 --app-id stefanthepro-eow-library-aarch64
"""
import argparse
import gzip
import hashlib
import io
import json
import os
import re
import sys
import tarfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "packaging")
DIST = os.path.join(ROOT, "dist")
DEFAULT_APP_ID = "stefanthepro-eow-library"
PLATFORMS = ("x86_64", "aarch64")
REQUIRED_LANGS = ["zh-cn", "zh-hk", "en-us", "ko-kr", "ja-jp", "de-de", "fr-fr", "it-it", "es-es",
                  "hu-hu", "pl-pl", "tr-tr", "ru-ru", "pt-pt", "cs-cz", "da-dk", "nl-nl", "nb-no",
                  "sv-se", "el-gr", "ro-ro", "th-th", "vi-vn", "id-id", "ar-sa", "he-il"]


def lf_bytes(path):
    data = open(path, "rb").read()
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def base_config():
    return json.loads(lf_bytes(os.path.join(PKG, "config.ini")).decode("utf-8"))


def variant_config(platform=None, app_id=None):
    base = base_config()
    cfg = json.loads(json.dumps(base))
    if platform:
        cfg["platform"] = platform
    if app_id:
        cfg["id"] = app_id
        cfg["icon"] = f"/images/icons/{app_id}.svg"
        cfg["compose_project"] = app_id
    return cfg


def variant_compose(cfg):
    base_id = base_config()["id"]
    dc = lf_bytes(os.path.join(PKG, "docker-compose.yml")).decode("utf-8")
    if cfg["id"] != base_id:
        dc = dc.replace(base_id, cfg["id"])
    return dc


def validate_icon(svg_path):
    errors = []
    if not svg_path.endswith(".svg") or os.path.getsize(svg_path) > 50 * 1024:
        errors.append("icon must be SVG <= 50 KB")
    data = open(svg_path, "rb").read()
    if b"viewBox" not in data:
        errors.append("icon missing viewBox")
    text = data.decode("utf-8", "replace")
    low = text.lower()
    if "<!doctype" in low or "<!entity" in low:
        errors.append("icon must not contain DOCTYPE/ENTITY directives")
    for tag in ("script", "foreignobject", "iframe", "object", "embed"):
        if re.search(r"<\s*(?:\w+:)?" + tag + r"\b", low):
            errors.append(f"icon must not contain <{tag}>")
    if re.search(r"\son[a-z]+\s*=", low):
        errors.append("icon must not contain on* event attributes")
    if re.search(r"(?:xlink:)?href\s*=\s*['\"]\s*(?:javascript|vbscript|file|ftp|about|blob):", low):
        errors.append("icon contains a forbidden href scheme")
    try:
        ET.fromstring(data)
    except ET.ParseError as e:
        errors.append(f"icon is not valid XML: {e}")
    return errors


def validate(platform=None, app_id=None):
    errors = []
    cfg = variant_config(platform, app_id)
    for field in ["id", "icon", "publisher", "exec", "version", "help", "category", "platform",
                  "application_type", "user", "depend", "compose_project", "path", "open_path"]:
        if field not in cfg or cfg[field] in ("", None, []):
            errors.append(f"config.ini missing/empty field: {field}")
    if cfg.get("id") != (app_id or DEFAULT_APP_ID):
        errors.append("config.ini id mismatch")
    if cfg.get("icon") != f"/images/icons/{cfg.get('id')}.svg":
        errors.append("config.ini icon path must be /images/icons/<id>.svg")
    if cfg.get("platform") not in PLATFORMS:
        errors.append(f"config.ini platform must be one of {PLATFORMS}")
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

    # language checks (the 14 platform-required sections must be present; we ship 26)
    lang = lf_bytes(os.path.join(PKG, f"{DEFAULT_APP_ID}.lang")).decode("utf-8")
    tags = re.findall(r"^\[([a-z]{2}-[a-z]{2})\]\s*$", lang, re.M)
    if tags != REQUIRED_LANGS:
        errors.append(f"language tags mismatch/order: got {len(tags)}: {tags}")
    for tag in REQUIRED_LANGS:
        m = re.search(r"^\[" + re.escape(tag) + r"\]\s*$(.*?)(?=^\[|\Z)", lang, re.M | re.S)
        sec = m.group(1) if m else ""
        for fld in ("name", "auth", "descript"):
            mm = re.search(r"^\s*" + fld + r"\s*=\s*\"(.*)\"\s*$", sec, re.M)
            if not mm or not mm.group(1).strip():
                errors.append(f"lang [{tag}] missing/empty {fld}")

    svg = os.path.join(PKG, f"{DEFAULT_APP_ID}.svg")
    errors.extend(validate_icon(svg))

    # compose checks (TOS 7 Chapter 9: Docker Hub image only, single non-root
    # service with a healthcheck, literal environment values, no prohibited keys)
    dc = variant_compose(cfg)
    aid = cfg["id"]
    for needle in [f"container_name: {aid}", f"/Volume1/DockerAppData/{aid}/data:/data",
                   "restart: unless-stopped", "healthcheck:", "user: \"1000:1000\"",
                   "x-app-meta:", "port: 8787", "8787:8080", "8888:8081",
                   "http://localhost:8080/health"]:
        if needle not in dc:
            errors.append(f"docker-compose missing: {needle}")
    for forbidden in ("ghcr.io", "quay.io", "privileged:", "network_mode: host", "${"):
        if forbidden in dc:
            errors.append(f"docker-compose contains TOS-disallowed value: {forbidden}")
    if re.search(r":latest\b", dc):
        errors.append("docker-compose must not use :latest")
    want_img = f"stefanyasin/eow-library-builder:{cfg.get('version')}"
    images = re.findall(r"^\s*image:\s*(\S+)\s*$", dc, re.M)
    if images != [want_img]:
        errors.append(f"docker-compose must use exactly one Docker Hub image matching config version: {want_img} (got {images})")
    return errors, cfg


def build(platform=None, app_id=None, dist_dir=None):
    errors, cfg = validate(platform, app_id)
    if errors:
        raise ValueError("validation failed: " + "; ".join(errors))
    dist = dist_dir or DIST
    os.makedirs(dist, exist_ok=True)
    aid = cfg["id"]
    out_path = os.path.join(dist, f"{aid}.tar.gz")
    dc = variant_compose(cfg).encode("utf-8")
    config_bytes = (json.dumps(cfg, indent=2) + "\n").encode("utf-8")
    lang_bytes = lf_bytes(os.path.join(PKG, f"{DEFAULT_APP_ID}.lang"))
    svg_bytes = lf_bytes(os.path.join(PKG, f"{DEFAULT_APP_ID}.svg"))
    files = [
        ("config.ini", config_bytes),
        (f"{aid}.lang", lang_bytes),
        (f"{aid}.svg", svg_bytes),
        ("docker-compose.yml", dc),
    ]
    # Fixed tar metadata + gzip mtime=0 so repeated builds are byte-for-byte reproducible.
    with open(out_path, "wb") as raw_out:
        with gzip.GzipFile(filename="", fileobj=raw_out, mode="wb", mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode="w", format=tarfile.GNU_FORMAT) as tf:
                for name, data in files:
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    info.mode = 0o644
                    info.mtime = 1766707200  # fixed timestamp for reproducible builds
                    info.uid = 0
                    info.gid = 0
                    info.uname = ""
                    info.gname = ""
                    tf.addfile(info, io.BytesIO(data))
    sha = hashlib.sha256(open(out_path, "rb").read()).hexdigest()
    open(out_path + ".sha256", "w", encoding="utf-8").write(f"{sha}  {aid}.tar.gz\n")
    return {"path": out_path, "sha256": sha, "size": os.path.getsize(out_path), "config": cfg}


def main():
    ap = argparse.ArgumentParser(description="Build TerraMaster TOS 7 Docker app package(s)")
    ap.add_argument("--platform", choices=PLATFORMS, default=None, help="target architecture (default: config.ini value)")
    ap.add_argument("--app-id", default=None, help="override app id (for a separate architecture listing)")
    ap.add_argument("--validate-only", action="store_true")
    args = ap.parse_args()
    errs, cfg = validate(args.platform, args.app_id)
    if errs:
        print("VALIDATION FAILED:")
        for e in errs:
            print(" -", e)
        sys.exit(1)
    print("Validation OK. Version:", cfg.get("version"), "Platform:", cfg.get("platform"), "App ID:", cfg.get("id"))
    if args.validate_only:
        return
    res = build(args.platform, args.app_id)
    print(f"Built {res['path']} ({res['size']} bytes) sha256={res['sha256']}")


if __name__ == "__main__":
    main()
