import hashlib
import importlib.util
import json
import pathlib
import re
import tarfile

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_package_test", ROOT / "packaging" / "build_package.py")
bp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bp)


def test_x86_package_validates_and_builds(tmp_path):
    errors, cfg = bp.validate()
    assert errors == []
    assert cfg["id"] == "stefanthepro-eow-library"
    assert cfg["platform"] == "x86_64"
    assert cfg["version"] == "1.2.1"
    res = bp.build(dist_dir=str(tmp_path))
    out = pathlib.Path(res["path"])
    assert out.name == "stefanthepro-eow-library.tar.gz"
    raw = out.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == res["sha256"]
    sha_file = out.with_name(out.name + ".sha256").read_text(encoding="utf-8")
    assert sha_file.split()[0] == res["sha256"]
    with tarfile.open(out, "r:gz") as tf:
        names = tf.getnames()
        assert sorted(names) == sorted(["config.ini", "stefanthepro-eow-library.lang",
                                        "stefanthepro-eow-library.svg", "docker-compose.yml"])
        config = json.loads(tf.extractfile("config.ini").read().decode("utf-8"))
        assert config["version"] == "1.2.1" and config["platform"] == "x86_64"
        compose = tf.extractfile("docker-compose.yml").read().decode("utf-8")
        assert "stefanyasin/eow-library-builder:1.2.1" in compose
        assert "ghcr.io" not in compose and "quay.io" not in compose
        assert "kiwix-serve" not in compose
        assert "${" not in compose
        assert tf.extractfile("stefanthepro-eow-library.lang").read().count(b"[en-us]") == 1
        assert b"viewBox" in tf.extractfile("stefanthepro-eow-library.svg").read()
    # byte-for-byte reproducible builds
    res2 = bp.build(dist_dir=str(tmp_path / "again"))
    assert res2["sha256"] == res["sha256"]


def test_aarch64_variant_package_builds(tmp_path):
    app_id = "stefanthepro-eow-library-aarch64"
    errors, cfg = bp.validate(platform="aarch64", app_id=app_id)
    assert errors == []
    assert cfg["platform"] == "aarch64" and cfg["id"] == app_id
    res = bp.build(platform="aarch64", app_id=app_id, dist_dir=str(tmp_path))
    out = pathlib.Path(res["path"])
    assert out.name == f"{app_id}.tar.gz"
    with tarfile.open(out, "r:gz") as tf:
        names = tf.getnames()
        assert sorted(names) == sorted(["config.ini", f"{app_id}.lang", f"{app_id}.svg", "docker-compose.yml"])
        config = json.loads(tf.extractfile("config.ini").read().decode("utf-8"))
        assert config["platform"] == "aarch64" and config["icon"] == f"/images/icons/{app_id}.svg"
        assert config["compose_project"] == app_id
        compose = tf.extractfile("docker-compose.yml").read().decode("utf-8")
        assert f"container_name: {app_id}" in compose
        assert f"/Volume1/DockerAppData/{app_id}/data:/data" in compose
        assert "stefanthepro-eow-library" not in compose.replace(app_id, "")


def test_invalid_icon_is_rejected(tmp_path):
    bad = tmp_path / "bad.svg"
    bad.write_text('<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', encoding="utf-8")
    errors = bp.validate_icon(str(bad))
    assert any("script" in e for e in errors)
    bad.write_text('<!DOCTYPE svg><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><rect onload="x"/></svg>', encoding="utf-8")
    errors = bp.validate_icon(str(bad))
    assert any("DOCTYPE" in e for e in errors) and any("on*" in e for e in errors)
    bad.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><a xlink:href="javascript:x"/></svg>', encoding="utf-8")
    assert any("href" in e for e in bp.validate_icon(str(bad)))


def test_compose_files_parse_and_are_pinned():
    for rel in ("docker-compose.yml", "packaging/docker-compose.yml"):
        doc = yaml.safe_load((ROOT / rel).read_text(encoding="utf-8"))
        assert "services" in doc
        services = doc["services"]
        assert len(services) == 1
        app = next(iter(services.values()))
        assert "eow-library-builder:1.2.1" in app["image"]
        assert "latest" not in app["image"]
        assert app["user"] == "1000:1000"
        assert any("8787:8080" in str(p) for p in app["ports"])
        assert any("8888:8081" in str(p) for p in app["ports"])
        assert "healthcheck" in app
    root_doc = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    root_app = next(iter(root_doc["services"].values()))
    assert root_app["volumes"] == ["./data:/data", "./import:/import:ro"]
    t = yaml.safe_load((ROOT / "packaging" / "docker-compose.yml").read_text(encoding="utf-8"))
    assert t["x-app-meta"]["web"]["port"] == 8787
    pkg_app = next(iter(t["services"].values()))
    assert pkg_app["image"].startswith("stefanyasin/")
    assert "/Volume1/DockerAppData/stefanthepro-eow-library/data:/data" in pkg_app["volumes"]


def test_dockerfile_standards():
    text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "USER 1000:1000" in text
    assert "HEALTHCHECK" in text
    assert "/health" in text
    assert "org.opencontainers.image.source" in text
    assert "org.opencontainers.image.license" in text
    assert "kiwix-tools" in text
    assert "USER root" not in text.split("USER 1000:1000")[1]
    # no secrets in Dockerfile
    assert not re.search(r"(?i)(api[_-]?key|token|password)\s*=", text.replace("PYTHONUNBUFFERED=1", ""))
    # bundled kiwix-serve supervisor entrypoint
    entry = (ROOT / "scripts" / "entrypoint.sh").read_text(encoding="utf-8")
    assert "kiwix-serve" in entry and "exec python3 /app/server.py" in entry
    assert 'CMD ["/scripts/entrypoint.sh"]' in text


def test_lang_file_contains_platform_required_sections():
    text = (ROOT / "packaging" / "stefanthepro-eow-library.lang").read_text(encoding="utf-8")
    tags = re.findall(r"^\[([a-z]{2}-[a-z]{2})\]\s*$", text, re.M)
    required14 = ["zh-cn", "zh-hk", "en-us", "fr-fr", "de-de", "it-it", "es-es", "hu-hu", "ja-jp",
                  "ko-kr", "pl-pl", "ru-ru", "tr-tr", "pt-pt"]
    for tag in required14:
        assert tag in tags
        assert re.search(r"\[" + tag + r"\][\s\S]*?name\s*=\s*\"[^\"]+\"", text)
    assert len(tags) == 26
