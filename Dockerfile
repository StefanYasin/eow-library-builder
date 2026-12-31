FROM python:3.15-slim-bookworm

ARG APP_VERSION=1.2.1
LABEL org.opencontainers.image.title="EOW Library Builder" \
      org.opencontainers.image.description="Self-hosted resilient offline library builder for NAS and Docker" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.license="MIT" \
      org.opencontainers.image.source="https://github.com/StefanYasin/eow-library-builder" \
      org.opencontainers.image.authors="StefanThePro" \
      org.opencontainers.image.vendor="StefanThePro"

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TZ=Etc/UTC \
    EOW_ROOT=/data/EOW-Library \
    EOW_SCRIPTS_DIR=/scripts \
    EOW_HOST=0.0.0.0 \
    EOW_PORT=8080 \
    EOW_KIWIX_PORT=8081 \
    HF_HUB_DISABLE_TELEMETRY=1

RUN apt-get update && apt-get install -y --no-install-recommends \
      aria2 ca-certificates curl wget file jq unzip p7zip-full rsync tmux procps git rclone kiwix-tools \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -U "huggingface_hub[cli]" internetarchive \
    && groupadd -g 1000 eow \
    && useradd -u 1000 -g 1000 -m -d /home/eow -s /bin/bash eow

COPY scripts /scripts
COPY app /app

RUN chmod +x /scripts/*.sh /scripts/*.py \
    && chown -R root:root /app /scripts \
    && chmod -R a+rX /app /scripts \
    && mkdir -p /data/EOW-Library /_state /_logs /import \
    && chown -R 1000:1000 /data /home/eow

WORKDIR /app
USER 1000:1000
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8080/health || exit 1

CMD ["/scripts/entrypoint.sh"]
