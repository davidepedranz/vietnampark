# syntax=docker/dockerfile:1.7
FROM node:24-slim AS builder
RUN corepack enable
WORKDIR /app

# Frontend Sentry DSN baked into the bundle at build time. Empty value
# means the SDK init becomes a no-op (see frontend/src/lib/sentry-init.ts).
ARG VITE_SENTRY_DSN
ENV VITE_SENTRY_DSN=$VITE_SENTRY_DSN

COPY package.json pnpm-lock.yaml ./
RUN --mount=type=cache,target=/root/.local/share/pnpm/store \
    pnpm install --frozen-lockfile
COPY . .
RUN pnpm build

FROM nginx:alpine AS runtime
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 8001
