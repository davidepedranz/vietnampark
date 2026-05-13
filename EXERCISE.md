# VietnamPark - Exercise

Hands-on exercise that follows the observability lecture in [`slides/lecture.pdf`](slides/lecture.pdf). The exercise reuses the same application: a parking-lot demo with `frontend`, `api`, `worker`, `plate-recognizer`, PostgreSQL, Prometheus, Loki, Grafana, and the simulated gate endpoints.

The exercise is incremental. Each step builds on the previous one. The repository carries a git tag for the end-state of each step (`step-1` through `step-5`): if you fall behind on a step, check out the next tag and continue from there. **Try each step on your own first - that is where the learning is.**

To skip ahead:

```sh
git checkout step-3    # jumps to the end of step 3
mise run reset         # pick up any new services or dashboards
```

Before you start, follow the [`README.md`](README.md) to set up the toolchain (`mise install && mise run setup`) and confirm `mise run exercise` brings the stack up cleanly. Steps 2 onwards run `plate-recognizer` on the host while the rest of the services stay in Docker, so you need a working local Python environment, not just Docker.

Reference documentation you will reach for repeatedly:

- [structlog](https://www.structlog.org/) - structured logging library used across the backend.
- [Grafana Loki - LogQL introduction](https://grafana.com/docs/loki/latest/query/) and the [`logfmt` parser](https://grafana.com/docs/loki/latest/query/log_queries/#logfmt).
- [Prometheus - PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) and the [Python client](https://github.com/prometheus/client_python).
- [Grafana - panels and visualizations](https://grafana.com/docs/grafana/latest/panels-visualizations/).

## Step 1 - Logs from the shell

Before reaching for Grafana, get a feel for what structured logs let you do from a plain shell. The `api` service emits gate decisions as logfmt with an event name of `gate_entry_decision` or `gate_exit_decision`, plus fields like `plate=`, `decision=allow|deny`, `reason=...`.

**Goal.** Answer real questions about gate decisions using only UNIX tools like `cat`, `tail`, `grep`, `sed`, `sort`, `uniq`, `awk`, `wc`.

You have two log sources to choose from:

- **A. Live stack.** Bring everything up with `mise run lecture`. Open http://localhost:8001/, log in as `admin`, then go to http://localhost:8001/demo/settings and start the load generator so there is real traffic. Then read the logs with `docker compose logs api --tail=10000`.
- **B. Captured log.** Use the shipped `assets/sample-api.log` - a pre-recorded run of the `api` service with a mix of gate decisions, page views, auth, etc. Large enough for the questions below to give interesting answers, small enough to grep instantly.

### Questions

Answer each one with a single shell pipeline. Write the command and the result; do not screenshot Grafana.

1. **How many gate-entry decisions in total?**
2. **How many were allowed vs denied?** (one count per outcome, sorted by frequency).
3. **Top 5 deny reasons at the entry gate.** (e.g. `lot_full`, `plate_not_recognized`, `unknown_plate`, ...).
4. **Top 5 plates that were rejected most often.** Useful for the "who keeps trying to sneak in" report.

### Solution

Answers run against the shipped `assets/sample-api.log`. Each command is a single shell pipeline using only the tools called out in the exercise (`grep`, `sed`, `sort`, `uniq`, `wc`, `awk`). No `jq`, no JSON parser, no SQL.

The point is not the specific pipelines below - many shapes work. The point is to feel how `grep` + `sed` + `sort` + `uniq` compose on structured logs. The numbers below are exact against the shipped log; if you generated your own against the live stack, the values will differ but the queries are the same.

**Q1 - How many gate-entry decisions in total?**

```sh
grep -c 'event=gate_entry_decision' assets/sample-api.log
```

```
2475
```

`grep -c` counts matching lines directly - no need to pipe through `wc`.

**Q2 - How many were allowed vs denied?**

```sh
grep -oE 'decision=(allow|deny)' assets/sample-api.log | sort | uniq -c | sort -rn
```

```
2461 decision=deny
  14 decision=allow
```

`grep -oE` prints only the matched substring (so each line shrinks to `decision=allow` or `decision=deny`), `sort | uniq -c` counts them, and `sort -rn` puts the largest first.

**Q3 - Top 5 deny reasons at the entry gate**

```sh
grep -oE 'decision=deny_[a-z_]+' assets/sample-api.log | sort | uniq -c | sort -rn | head -5
```

```
1723 decision=deny_already_inside
 738 decision=deny_unrecognized
```

Gotcha: a naive `deny_[a-z]*` regex stops at the first underscore and collapses `deny_recognizer_error` into `deny_recognizer`. Use `[a-z_]+` so multi-word reasons survive.

**Q4 - Top 5 plates that were rejected most often**

```sh
grep 'event=gate_entry_decision' assets/sample-api.log \
  | grep 'decision=deny' \
  | grep -oE 'plate=[A-Z0-9]+' \
  | cut -d= -f2 \
  | sort | uniq -c | sort -rn | head -5
```

```
 263 LW534DK
 253 EB012CX
 247 XB145SW
 246 JW693MB
 244 SA174SS
```

The first two `grep`s narrow the stream to deny decisions, `grep -oE` extracts just the `plate=...` field, and `cut -d= -f2` strips the prefix so the final report shows plate values only. The "who keeps trying to sneak in" report.

A one-grep variant with `awk` works too if you prefer:

```sh
awk '/event=gate_entry_decision/ && /decision=deny/ { for (i=1;i<=NF;i++) if ($i ~ /^plate=[A-Z0-9]+$/) print substr($i, 7) }' assets/sample-api.log \
  | sort | uniq -c | sort -rn | head -5
```

Same output, different feel - `awk` is friendlier when you start combining fields.

## Step 2 - Add logs to plate-recognizer

Up to now `plate-recognizer` was a "vendor" stand-in: an opaque service we called over HTTP. As of this exercise we have acquired it, so it is ours to instrument. Open `backend/plate-recognizer/src/plate_recognizer/` and confirm: there is no `_LOGGER.info(...)` anywhere in the routes or services. The plumbing, however, is already in place - `shared/logging.py` configures [structlog](https://www.structlog.org/) to render logfmt on stdout and, because we run this service on the host in `exercise` mode (outside Docker, where Promtail cannot see it), it also installs a `LokiHandler` that pushes log lines directly to Loki. You only need to start emitting events; they will show up in Grafana on their own.

**Goal.** Emit a structured log line per recognition request, rich enough to answer the questions below from Loki or `docker compose logs plate-recognizer`. By the end of this step we want to be able to extract:

- Request count over time
- Error count over time
- Distribution of confidence scores

Before you start, make sure the database has data to recognize against. Open http://localhost:8001/, log in as `admin`, then go to http://localhost:8001/demo/settings and click **Seed (normal)** to populate the database with example users, plates, and reservations.

## Step 3 - Loki and Grafana

The three questions from step 2 are now answerable from Grafana without re-deploying anything: the events are already flowing to Loki.

**Goal.** Build a Grafana dashboard that answers them.

### Tasks

1. Open http://localhost:8001/demo/settings, find the load generator, start a moderate run. Let it run for a couple of minutes so there is enough data.
2. Build a Grafana dashboard with three panels, all sourced from Loki. See the [LogQL introduction](https://grafana.com/docs/loki/latest/query/) and the [`logfmt` parser](https://grafana.com/docs/loki/latest/query/log_queries/#logfmt) docs as you go:
   - **Rate** - request rate from the `recognize_request` event, as a time series.
   - **Errors** - same query, filtered to `outcome="error"`. Show as a time series next to the rate, or as a single-stat with sparkline.
   - **Confidence** - extract `confidence` with `| logfmt | unwrap confidence` and render as a [histogram panel](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/histogram/).
3. Stick to those three panels. Resist the urge to add eight more.

A reference solution dashboard is shipped under `observability/grafana/dashboards/exercise-step-3.json` once you reach `step-3`. Compare yours against it.

## Step 4 - Add metrics to plate-recognizer

Logs answer the same questions as metrics, but at a cost: every panel pays for log parsing on every query. Metrics pre-aggregate at write time, which is the canonical RED setup (Rate, Errors, Duration) we showed on slide 22 of the lecture.

**Goal.** Re-instrument `plate-recognizer` with Prometheus metrics covering the same three questions.

### Tasks

1. [`prometheus-client`](https://github.com/prometheus/client_python) is already a declared dependency of `plate-recognizer` - you do not need to add it.
2. Expose `/metrics` on the FastAPI app. The shortest path is to mount the Prometheus ASGI handler with [`make_asgi_app()`](https://prometheus.github.io/client_python/exporting/http/asgi/) as a sub-app on `/metrics`; alternatively, [`prometheus-fastapi-instrumentator`](https://github.com/trallnag/prometheus-fastapi-instrumentator) wires the same endpoint plus a few HTTP middleware metrics.
3. Define and emit:
   - `plate_recognizer_requests_total` (Counter, labels: `outcome="ok"|"error"|"no_match"`)
   - `plate_recognizer_request_duration_seconds` (Histogram, buckets `[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5]` are fine).
   - Errors live on the counter's `outcome` label - no separate `errors_total` needed.
4. Check the scrape config. `observability/prometheus/prometheus.yml` already has a `plate-recognizer` job pointing at `plate-recognizer:8004` (the in-compose DNS name). There is also a sibling `observability/prometheus/prometheus.exercise.yml` that `mise run exercise` swaps in: it points the same job at `host.docker.internal:8004` so Prometheus inside Docker can scrape the plate-recognizer process you run on the host while developing on it. Skim both files and note which one is active in your run mode.
5. Verify in the Prometheus UI ([scrape targets](http://localhost:9090/targets)) that the new target is `UP` and that `rate(plate_recognizer_requests_total[1m])` returns a value. The [PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) and [functions reference](https://prometheus.io/docs/prometheus/latest/querying/functions/) are worth a skim if `rate`, `histogram_quantile`, and `$__rate_interval` are new.

## Step 5 - Prometheus and Grafana

Same dashboard as step 3, but built on Prometheus queries. Compare resolution, query speed, and cost (intuitively) with the Loki version.

**Goal.** Build the RED dashboard on top of the metrics from step 4.

### Tasks

1. Build a Grafana dashboard with three RED panels for `plate-recognizer`. Skim the [PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) and [functions reference](https://prometheus.io/docs/prometheus/latest/querying/functions/) before you start.
   - **R - Rate**: compute the per-second request rate from `plate_recognizer_requests_total`. Hints: [`rate()`](https://prometheus.io/docs/prometheus/latest/querying/functions/#rate) over a range vector, [`sum by (...)`](https://prometheus.io/docs/prometheus/latest/querying/operators/#aggregation-operators) to split or merge by `outcome`, and [`$__rate_interval`](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/#__rate_interval) so the range adapts to the panel resolution.
   - **E - Errors**: an error *ratio* (percentage of requests that failed), not a raw rate. Hint: divide the error rate by the total rate, both computed from the same counter; pick a fixed window like `[1m]` or `[5m]` so the ratio stays readable.
   - **D - Duration**: P50 / P95 / P99 latency from the histogram. Hint: feed `plate_recognizer_request_duration_seconds_bucket` into [`histogram_quantile`](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile), keeping the `le` label in the aggregation - one series per quantile.
2. Drive the dashboard from http://localhost:8001/demo/settings - bump the request rate, watch the panels react. The existing demo settings on `plate-recognizer` already support latency and failure injection if you want to see the panels move.

A reference solution dashboard is shipped under `observability/grafana/dashboards/exercise-step-5.json` once you reach `step-5`.

### Reflection

The Loki dashboard from step 3 and the Prometheus dashboard from step 5 answer the same questions. Which one would you keep if you had to drop one? On what axis (cost, fidelity, latency, retention)?
