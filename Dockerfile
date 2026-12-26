FROM python:3.12-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    TZ=America/Toronto \
    EOW_ROOT=/data/EOW-Library \
    EOW_SCRIPTS_DIR=/scripts \
    EOW_HOST=0.0.0.0 \
    EOW_PORT=8080 \
    HF_HUB_DISABLE_TELEMETRY=1

RUN apt-get update && apt-get install -y --no-install-recommends \
      aria2 ca-certificates curl wget file jq unzip p7zip-full rsync tmux procps git rclone \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -U "huggingface_hub[cli]" internetarchive \
    && groupadd -g 1000 eow \
    && useradd -u 1000 -g 1000 -m -d /home/eow -s /bin/bash eow

COPY scripts /scripts
COPY app /app

RUN chmod +x /scripts/*.sh /scripts/*.py \
    && chown -R root:root /app /scripts \
    && chmod -R a+rX /app /scripts \
    && mkdir -p /data/EOW-Library /_state /_logs \
    && chown -R 1000:1000 /data /home/eow

WORKDIR /app
USER 1000:1000
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8080/health || exit 1

CMD ["python3", "/app/server.py"]
