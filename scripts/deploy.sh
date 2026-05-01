#!/usr/bin/env bash
# AI Truster one-shot deploy script.
#
# Usage:
#   ./scripts/deploy.sh start     # install deps + launch backend & frontend (default)
#   ./scripts/deploy.sh stop      # stop running services
#   ./scripts/deploy.sh restart
#   ./scripts/deploy.sh status
#   ./scripts/deploy.sh logs [backend|frontend]
#
# Environment overrides:
#   BACKEND_PORT   default 8000
#   FRONTEND_PORT  default 3000
#   BACKEND_HOST   default 0.0.0.0
#   FRONTEND_HOST  default 0.0.0.0
#   BACKEND_URL    default http://127.0.0.1:$BACKEND_PORT  (used by frontend rewrites)
#   PYTHON         default python3
#
# The frontend uses the prebuilt ./frontend/.next from the repo, so no `next build`
# is needed at deploy time. If you want to rebuild, pass REBUILD=1.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_DIR="$ROOT/.run"
LOG_DIR="$RUN_DIR/logs"
mkdir -p "$RUN_DIR" "$LOG_DIR"

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"
BACKEND_HOST="${BACKEND_HOST:-0.0.0.0}"
FRONTEND_HOST="${FRONTEND_HOST:-0.0.0.0}"
BACKEND_URL="${BACKEND_URL:-http://127.0.0.1:${BACKEND_PORT}}"
PYTHON="${PYTHON:-python3}"
REBUILD="${REBUILD:-0}"

BACKEND_DIR="$ROOT/backend"
FRONTEND_DIR="$ROOT/frontend"
VENV_DIR="$BACKEND_DIR/.venv"

BACKEND_PID="$RUN_DIR/backend.pid"
FRONTEND_PID="$RUN_DIR/frontend.pid"
BACKEND_LOG="$LOG_DIR/backend.log"
FRONTEND_LOG="$LOG_DIR/frontend.log"

color() { printf "\033[%sm%s\033[0m\n" "$1" "$2"; }
info()  { color "1;34" "==> $*"; }
warn()  { color "1;33" "!!  $*"; }
ok()    { color "1;32" " ✓  $*"; }
fail()  { color "1;31" " ✗  $*"; exit 1; }

require() {
  command -v "$1" >/dev/null 2>&1 || fail "missing dependency: $1"
}

is_running() {
  local pidfile="$1"
  [ -f "$pidfile" ] && kill -0 "$(cat "$pidfile")" 2>/dev/null
}

setup_backend() {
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

setup_frontend() {
  info "Setting up frontend (npm install)"
  require npm
  cd "$FRONTEND_DIR"
  npm install --no-audit --no-fund --loglevel=error >/dev/null
  if [ "$REBUILD" = "1" ] || [ ! -d "$FRONTEND_DIR/.next" ]; then
    info "Building frontend (next build)"
    ./node_modules/.bin/next build >/dev/null
  else
    ok "Using prebuilt .next/ from repo"
  fi
  cd "$ROOT"
  ok "Frontend ready"
}

start_backend() {
  if is_running "$BACKEND_PID"; then
    warn "Backend already running (pid $(cat "$BACKEND_PID"))"
    return
  fi
  info "Starting backend on ${BACKEND_HOST}:${BACKEND_PORT}"
  cd "$BACKEND_DIR"
  nohup "$VENV_DIR/bin/uvicorn" app.main:app \
    --host "$BACKEND_HOST" --port "$BACKEND_PORT" --log-level info \
    >"$BACKEND_LOG" 2>&1 &
  echo $! >"$BACKEND_PID"
  cd "$ROOT"

  for _ in $(seq 1 30); do
    if curl -fsS "http://127.0.0.1:${BACKEND_PORT}/api/health" >/dev/null 2>&1; then
      ok "Backend healthy at http://${BACKEND_HOST}:${BACKEND_PORT}"
      return
    fi
    sleep 1
  done
  fail "Backend did not become healthy — see $BACKEND_LOG"
}

start_frontend() {
  if is_running "$FRONTEND_PID"; then
    warn "Frontend already running (pid $(cat "$FRONTEND_PID"))"
    return
  fi
  info "Starting frontend on ${FRONTEND_HOST}:${FRONTEND_PORT} (BACKEND_URL=${BACKEND_URL})"
  cd "$FRONTEND_DIR"
  BACKEND_URL="$BACKEND_URL" nohup ./node_modules/.bin/next start \
    -H "$FRONTEND_HOST" -p "$FRONTEND_PORT" \
    >"$FRONTEND_LOG" 2>&1 &
  echo $! >"$FRONTEND_PID"
  cd "$ROOT"

  for _ in $(seq 1 30); do
    if curl -fsS "http://127.0.0.1:${FRONTEND_PORT}/" >/dev/null 2>&1; then
      ok "Frontend live at http://${FRONTEND_HOST}:${FRONTEND_PORT}"
      return
    fi
    sleep 1
  done
  fail "Frontend did not become live — see $FRONTEND_LOG"
}

stop_one() {
  local name="$1" pidfile="$2"
  if is_running "$pidfile"; then
    local pid
    pid=$(cat "$pidfile")
    info "Stopping $name (pid $pid)"
    kill "$pid" 2>/dev/null || true
    for _ in $(seq 1 10); do
      kill -0 "$pid" 2>/dev/null || break
      sleep 1
    done
    if kill -0 "$pid" 2>/dev/null; then
      warn "$name did not exit cleanly — sending SIGKILL"
      kill -9 "$pid" 2>/dev/null || true
    fi
    rm -f "$pidfile"
    ok "$name stopped"
  else
    warn "$name is not running"
    rm -f "$pidfile"
  fi
}

cmd_start() {
  setup_backend
  setup_frontend
  start_backend
  start_frontend
  echo
  ok "All services running."
  echo "    backend  :  http://127.0.0.1:${BACKEND_PORT}/api/health"
  echo "    frontend :  http://127.0.0.1:${FRONTEND_PORT}/"
  echo "    logs     :  $LOG_DIR"
  echo "    stop     :  $0 stop"
}

cmd_stop() {
  stop_one frontend "$FRONTEND_PID"
  stop_one backend  "$BACKEND_PID"
}

cmd_restart() {
  cmd_stop
  cmd_start
}

cmd_status() {
  for entry in "backend $BACKEND_PID $BACKEND_PORT" "frontend $FRONTEND_PID $FRONTEND_PORT"; do
    set -- $entry
    local name=$1 pidfile=$2 port=$3
    if is_running "$pidfile"; then
      ok "$name running (pid $(cat "$pidfile"), port $port)"
    else
      warn "$name not running"
    fi
  done
}

cmd_logs() {
  local which="${1:-backend}"
  case "$which" in
    backend)  tail -n 200 -f "$BACKEND_LOG" ;;
    frontend) tail -n 200 -f "$FRONTEND_LOG" ;;
    *) fail "logs target must be 'backend' or 'frontend'" ;;
  esac
}

action="${1:-start}"
shift || true
case "$action" in
  start)   cmd_start ;;
  stop)    cmd_stop ;;
  restart) cmd_restart ;;
  status)  cmd_status ;;
  logs)    cmd_logs "${1:-backend}" ;;
  *) fail "unknown action: $action (use start|stop|restart|status|logs)" ;;
esac
