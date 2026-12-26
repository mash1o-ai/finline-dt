FROM ghcr.io/astral-sh/uv:0.13.9 AS uv
FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils tesseract-ocr-eng tesseract-ocr-hin tesseract-ocr && rm -rf /var/lib/apt/lists/*
# Mount build inputs read-only. Only the locked environment and runtime files
# are installed, avoiding repeated copies of the Python base on VFS builders.
RUN --mount=type=bind,from=uv,source=/uv,target=/usr/local/bin/uv \
    --mount=type=bind,target=/source \
    --mount=type=secret,id=build_ca,target=/run/secrets/build_ca \
    set -eu; \
    if test -f /run/secrets/build_ca; then export SSL_CERT_FILE=/run/secrets/build_ca; fi; \
    groupadd --gid 10001 finlife; \
    useradd --uid 10001 --gid finlife --no-create-home finlife; \
    install -d -o finlife -g finlife -m 0700 /data; \
    mkdir /app && cd /app; \
    cp /source/pyproject.toml /source/uv.lock .; \
    uv sync --locked --no-dev --no-install-project --no-cache; \
    cp -R /source/app /source/alembic /source/container-start.sh .; \
    chmod -R a+rX app alembic container-start.sh
WORKDIR /app
ENV FINLIFE_DB=/data/finlife.sqlite PYTHONUNBUFFERED=1
USER finlife
EXPOSE 8000
CMD ["/bin/sh", "/app/container-start.sh"]
