#!/usr/bin/env bash
#
# Supervisor for `mise run dev` and `mise run exercise`.
#
# Usage:
#   run-host-stack.sh <mode> <name>:<cmd> [<name>:<cmd> ...]
#
# <mode> is `dev` or `exercise` and selects the compose overrides
# applied on top of docker-compose.yml. Each subsequent positional
# argument is a host-side process to spawn, written as `name:cmd`. All
# host-side processes run from the backend/ directory so
# `uv run --package ...` resolves against the workspace; the frontend
# process passes a relative path back out via `pnpm --dir ../frontend`.
#
# The script brings compose up detached (with --wait so health checks
# pass before host processes start), then fans out the host processes.
# Ctrl-C, a fatal signal, or the death of any host process triggers a
# clean teardown: surviving children are killed and `compose down`
# removes the docker side.

set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "usage: $0 <dev|exercise> <name>:<cmd> [<name>:<cmd> ...]" >&2
  exit 2
fi

mode="$1"
shift

case "$mode" in
  dev)
    compose_files=(-f docker-compose.yml -f docker/compose.dev.yml)
    ;;
  exercise)
    compose_files=(-f docker-compose.yml -f docker/compose.exercise.yml)
    ;;
  *)
    echo "unknown mode: $mode (expected dev or exercise)" >&2
    exit 2
    ;;
esac

compose() { docker compose "${compose_files[@]}" "$@"; }

pids=()
cleanup() {
  trap '' INT TERM EXIT
  echo
  echo "[$mode] stopping host processes..."
  for p in "${pids[@]:-}"; do
    kill "$p" 2>/dev/null || true
  done
  # Wait briefly for graceful shutdown; ignore failures (already-dead pids).
  wait "${pids[@]:-}" 2>/dev/null || true
  echo "[$mode] stopping compose stack..."
  compose down
}
trap cleanup INT TERM EXIT

echo "[$mode] building and starting compose services..."
compose up -d --build --wait

# Tell host-side backend processes which run mode they are in. Settings
# defaults to "lecture" (the in-Docker case) so we only need to export
# when we are spawning on the host; the value flips the Loki push handler
# on, since Promtail (docker_sd) can't see our host stdout.
export VIETNAM_PARK_MODE="$mode"

echo "[$mode] starting host processes..."
for spec in "$@"; do
  name="${spec%%:*}"
  cmd="${spec#*:}"
  echo "  - $name: $cmd"
  ( cd backend && exec bash -c "$cmd" ) &
  pids+=($!)
done

cat <<EOF

[$mode] up. Ctrl-C to stop everything.

  discovery         http://localhost:8000
  frontend          http://localhost:8001
  api               http://localhost:8002
  worker            http://localhost:8003
  plate-recognizer  http://localhost:8004
  postgresql        localhost:55432 (vietnampark/postgres/postgres)
  grafana           http://localhost:3000
  prometheus        http://localhost:9090

EOF

# Wait for the first host process to exit; the EXIT trap then tears down
# the rest (surviving children + compose stack). `wait -n` is bash 4.3+;
# poll instead so we work on the bash 3.2 that ships with macOS.
while :; do
  for p in "${pids[@]}"; do
    if ! kill -0 "$p" 2>/dev/null; then
      echo "[$mode] process $p exited; tearing down"
      exit 1
    fi
  done
  sleep 1
done
