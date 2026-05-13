# VietnamPark

Live-demo parking-reservation system built for the Observability lecture of the "Fondamenti di Amministrazione di Sistema" class 2025-2026 of University of Trento.

This repository is the support material for the lecture: a fully-instrumented sample application plus the local observability stack (Prometheus, Grafana, Loki, Alertmanager) that wraps it. The accompanying lecture slides and hands-on exercise are in [`slides/lecture.pdf`](slides/lecture.pdf) and [`slides/exercise.pdf`](slides/exercise.pdf).

Disclaimer: the app is a teaching artifact - it exists to make logs, metrics, traces, and error capture concrete on stage. **Do not treat any of this as production code**. Auth is intentionally username-only, the gate API key ships in the frontend bundle, and `/demo/*` exposes failure-injection knobs to anyone who can reach the service.

## Getting started

Toolchain and project dependencies are managed by [mise](https://mise.jdx.dev). One bootstrap installs everything (Python 3.14, Node 24, uv, pnpm, plus the per-package dependencies):

```sh
mise install
mise run setup
```

The whole demo can be run end-to-end with just `docker compose`, but the exercise asks you to run parts of the stack outside Docker - so Docker alone is not enough if you plan to follow the hands-on section.

Three run modes are available, each `mise run <mode>`:

### `mise run lecture`

Everything runs in Docker. This is what the lecturer runs on stage and the simplest way to interact with the demo. No host toolchain needed beyond Docker itself.

If you don't have `mise` installed, you can use `docker` directly:

```sh
docker compose -f docker-compose.yml up --build
```

### `mise run exercise`

Everything run in Docker except `plate-recognizer`, which runs on the host. This is the mode the hands-on exercise targets: you iterate on the recognizer service locally while the rest of the stack stays in compose.

### `mise run dev`

The whole app on the host: `frontend`, `api`, `worker`, `plate-recognizer`. PostgreSQL and the observability stack run in Docker. This mode is meant for developing the lecture itself. The working environment needs the full Python + Node toolchain that `mise install` provides. We recommend `exercise` mode for convenience, but `dev` mode works as well for the exercise.

## Exercise

The hands-on exercise that accompanies the lecture is in [`EXERCISE.md`](EXERCISE.md). It walks through instrumenting `plate-recognizer` from zero observability up to a full RED dashboard, in five tagged steps.

## Architecture

### Application

The demo app is split into four services plus a database, all defined in [`docker-compose.yml`](docker-compose.yml):

- **`frontend`** - [React](https://react.dev) single-page application built with [Vite](https://vitejs.dev) and routed by [TanStack Router](https://tanstack.com/router). Server state is fetched through [TanStack Query](https://tanstack.com/query), styling is [Tailwind](https://tailwindcss.com), and a handful of UI primitives come from [shadcn/ui](https://ui.shadcn.com) for convenience. In `lecture` / `exercise` mode it is served by an [nginx](https://nginx.org) container that also reverse-proxies `/api/*` to the api; in `dev` mode Vite serves it on the host with the same port.
- **`api`** - [FastAPI](https://fastapi.tiangolo.com) application (Python 3.14, served by uvicorn) that owns the public REST surface: gate check-ins and check-outs, reservation booking, analytics events, and the admin-only `/demo/*` knobs for failure injection. Every request goes through structured logging and per-route metrics.
- **`worker`** - Companion Python process that runs alongside the api. It hosts two background loops: one expires stale reservations (the silent-failure demo target - a stalled loop is what the lecture's alert is built around), and one periodically counts cars currently inside the lot for the live dashboard gauge.
- **`plate-recognizer`** - Stateless FastAPI service that stands in for a third-party automatic license plate recognition vendor. A real computer-vision pipeline is out of scope for the lecture, so the service is mocked: it recognises only a small set of pre-defined images and returns a fake `{plate, confidence}` payload driven by a tunable JSON config. Treated as an external dependency throughout the lecture (its error pipeline and observability are deliberately not our concern).
- **`postgresql`** - [PostgreSQL](https://www.postgresql.org) holding everything stateful: reservations, plate manifest, analytics events. Published on host port `55432` so it does not collide with a local PostgreSQL.

### Observability

A complete observability stack runs alongside the app, almost entirely self-hosted from compose:

- **[Grafana](https://grafana.com/oss/grafana/)** is the single pane of glass on top of Prometheus, Loki, and PostgreSQL. Dashboards and datasources are provisioned from `observability/grafana/`. Anonymous admin access is enabled so the lecturer can demo without a login.
- **[Prometheus](https://prometheus.io)** scrapes metrics from api, worker, and plate-recognizer, with rule files for recording and alerting.
- **[Loki](https://grafana.com/oss/loki/)** stores logs.
- **[Promtail](https://grafana.com/docs/loki/latest/send-data/promtail/)** discovers running containers via the Docker socket and ships their stdout into Loki, labeling each line with the compose service name as `service=<name>`.
- **[Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/)** receives alerts from Prometheus. The notification routing is intentionally minimal - the lecture focuses on alert authoring, not on paging targets.
- **[Sentry](https://sentry.io)** captures unhandled exceptions and surfaces them with full stack traces, breadcrumbs, and release/environment context for the api, worker, and frontend.

Note: Sentry is the one component that is **not self-hosted** - we use the SaaS version. The repo ships with DSNs hardcoded in [`mise.toml`](mise.toml) under `[env]` (`VIETNAM_PARK_SENTRY_DSN` and `VITE_SENTRY_DSN`). DSNs are public identifiers, so committing them is fine, but the project they point at will be torn down shortly after the lecture is published. To keep Sentry working locally after that, create your own project on sentry.io and replace those two env vars in `mise.toml` with your own DSNs.

## License

All software in this repository is released under the [MIT License](https://opensource.org/license/mit) ([`LICENSE-MIT.txt`](LICENSE-MIT.txt)). The lecture slides and exercise material are released under [Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)](https://creativecommons.org/licenses/by-sa/4.0/) ([`LICENSE-CC-BY-SA-4.0.txt`](LICENSE-CC-BY-SA-4.0.txt)).
