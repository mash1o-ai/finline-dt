FROM node:24-bookworm-slim AS build
# Keep source and the dependency tree out of intermediate image layers.
RUN --mount=type=bind,target=/source \
    --mount=type=cache,target=/root/.npm \
    --mount=type=secret,id=build_ca,target=/run/secrets/build_ca \
    set -eu; \
    if test -f /run/secrets/build_ca; then export NODE_EXTRA_CA_CERTS=/run/secrets/build_ca; fi; \
    mkdir /app && cd /app; \
    cp /source/package*.json /source/index.html /source/tsconfig.json .; \
    cp -R /source/src .; \
    npm ci --include=dev --include=optional; \
    npm run build; \
    rm -rf node_modules

FROM nginxinc/nginx-unprivileged:1.28-alpine
COPY --chmod=644 nginx.conf /etc/nginx/conf.d/default.conf
COPY --chmod=644 nginx-routes.conf /etc/nginx/finlife-routes.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
