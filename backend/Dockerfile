FROM ghcr.io/astral-sh/uv:0.13.9 AS uv
FROM python:3.12-slim-bookworm AS build
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=secret,id=build_ca,target=/run/secrets/build_ca \
    if test -f /run/secrets/build_ca; then export SSL_CERT_FILE=/run/secrets/build_ca; fi; uv sync --locked --no-dev --no-install-project

FROM python:3.12-slim-bookworm
WORKDIR /app
RUN groupadd --gid 10001 finlife && useradd --uid 10001 --gid finlife --no-create-home finlife \
    && install -d -o finlife -g finlife -m 0700 /data
COPY --from=build /app/.venv /app/.venv
COPY app ./app
COPY alembic ./alembic
COPY container-start.sh ./
RUN chmod -R a+rX /app/app /app/alembic /app/container-start.sh
ENV FINLIFE_DB=/data/finlife.sqlite PYTHONUNBUFFERED=1
USER finlife
EXPOSE 8000
CMD ["/bin/sh", "/app/container-start.sh"]
