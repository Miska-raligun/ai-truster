#!/usr/bin/env bash
# AI Truster one-shot deploy script.
#
# The frontend ships as a prebuilt static export under frontend/out/ and is
# served by FastAPI on the same port as the API. So a deploy is just:
# create venv, install python deps, start uvicorn.
#
# Usage:
#   ./scripts/deploy.sh start     # default
#   ./scripts/deploy.sh stop
#   ./scripts/deploy.sh restart
#   ./scripts/deploy.sh status
#   ./scripts/deploy.sh logs
#
# Environment overrides:
#   PORT      default 8000
#   HOST      default 0.0.0.0
#   PYTHON    default python3
#   REBUILD=1 force a fresh `next build` (requires npm)

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_DIR="$ROOT/.run"
LOG_DIR="$RUN_DIR/logs"
mkdir -p "$RUN_DIR" "$LOG_DIR"

PORT="${PORT:-8000}"
HOST="${HOST:-0.0.0.0}"
PYTHON="${PYTHON:-python3}"
REBUILD="${REBUILD:-0}"

BACKEND_DIR="$ROOT/backend"
FRONTEND_DIR="$ROOT/frontend"
VENV_DIR="$BACKEND_DIR/.venv"

PIDFILE="$RUN_DIR/server.pid"
LOGFILE="$LOG_DIR/server.log"

color() { printf "\033[%sm%s\033[0m\n" "$1" "$2"; }
info()  { color "1;34" "==> $*"; }
warn()  { color "1;33" "!!  $*"; }
ok()    { color "1;32" " ✓  $*"; }
fail()  { color "1;31" " ✗  $*"; exit 1; }

require() { command -v "$1" >/dev/null 2>&1 || fail "missing dependency: $1"; }

is_running() {
  [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null
}

ensure_python_deps() {
  info "Setting up backend (python + ML-DSA-65 deps)"
  require "$PYTHON"
  if [ ! -d "$VENV_DIR" ]; then
    "$PYTHON" -m venv "$VENV_DIR"
  fi
  "$VENV_DIR/bin/pip" install --quiet --upgrade pip
  "$VENV_DIR/bin/pip" install --quiet -r "$BACKEND_DIR/requirements.txt"
  if [ ! -f "$BACKEND_DIR/.env" ]; then
    cp "$BACKEND_DIR/.env.example" "$BACKEND_DIR/.env"
    ok "Created backend/.env from template"
  fi
  ok "Backend ready"
}

ensure_frontend_bundle() {
  if [ "$REBUILD" = "1" ] || [ ! -f "$FRONTEND_DIR/out/index.html" ]; then
    info "Building static frontend (next build → frontend/out/)"
    require npm
    cd "$FRONTEND_DIR"
    npm install --no-audit --no-fund --loglevel=error >/dev/null
    ./node_modules/.bin/next build >/dev/null
    cd "$ROOT"
    ok "Frontend rebuilt"
  else
    ok "Using prebuilt frontend/out/ from repo"
  fi
}

start() {
  if is_running; then
    warn "Already running (pid $(cat "$PIDFILE"))"
    return
  fi
  ensure_python_deps
  ensure_frontend_bundle

  info "Starting server on ${HOST}:${PORT}"
  cd "$BACKEND_DIR"
  nohup "$VENV_DIR/bin/uvicorn" app.main:app \
    --host "$HOST" --port "$PORT" --log-level info \
    >"$LOGFILE" 2>&1 &
  echo $! >"$PIDFILE"
  cd "$ROOT"

  for _ in $(seq 1 30); do
    if curl -fsS "http://127.0.0.1:${PORT}/api/health" >/dev/null 2>&1; then
      ok "Server live: http://${HOST}:${PORT}/"
      echo "    health   : http://127.0.0.1:${PORT}/api/health"
      echo "    logs     : $LOGFILE"
      echo "    stop     : $0 stop"
      return
    fi
    sleep 1
  done
  fail "Server did not become healthy — see $LOGFILE"
}

stop() {
  if ! is_running; then
    warn "Server is not running"
    rm -f "$PIDFILE"
    return
  fi
  local pid; pid=$(cat "$PIDFILE")
  info "Stopping server (pid $pid)"
  kill "$pid" 2>/dev/null || true
  for _ in $(seq 1 10); do
    kill -0 "$pid" 2>/dev/null || break
    sleep 1
  done
  if kill -0 "$pid" 2>/dev/null; then
    warn "did not exit cleanly — sending SIGKILL"
    kill -9 "$pid" 2>/dev/null || true
  fi
  rm -f "$PIDFILE"
  ok "Server stopped"
}

status() {
  if is_running; then
    ok "Running (pid $(cat "$PIDFILE"), port $PORT)"
  else
    warn "Not running"
  fi
}

logs() {
  [ -f "$LOGFILE" ] || fail "No log file yet"
  tail -n 200 -f "$LOGFILE"
}

action="${1:-start}"
case "$action" in
  start)   start ;;
  stop)    stop ;;
  restart) stop; start ;;
  status)  status ;;
  logs)    logs ;;
  *) fail "unknown action: $action (use start|stop|restart|status|logs)" ;;
esac
