FROM node:24-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=build_ca,target=/run/secrets/build_ca \
    if test -f /run/secrets/build_ca; then export NODE_EXTRA_CA_CERTS=/run/secrets/build_ca; fi; \
    npm ci --include=dev --include=optional && ./node_modules/.bin/tsc --version
COPY index.html tsconfig.json ./
COPY src ./src
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.28-alpine
COPY --chmod=644 nginx.conf /etc/nginx/conf.d/default.conf
COPY --chmod=644 nginx-routes.conf /etc/nginx/finlife-routes.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
