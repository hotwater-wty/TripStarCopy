#!/usr/bin/env bash
# TripStar 一键停止脚本：优雅终止后台前后端服务、清理 PID 文件并核验端口释放

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
RUN_DIR="$ROOT_DIR/.run"
BACKEND_PID_FILE="$RUN_DIR/backend.pid"
FRONTEND_PID_FILE="$RUN_DIR/frontend.pid"

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"

info() { printf "\033[36m[INFO]\033[0m %s\n" "$1"; }
ok()   { printf "\033[32m[OK]\033[0m   %s\n" "$1"; }
warn() { printf "\033[33m[WARN]\033[0m %s\n" "$1"; }

is_tripstar_pid() {
  local pid="$1"
  local cmd
  cmd="$(ps -p "$pid" -o command= 2>/dev/null || true)"
  case "$cmd" in
    *"$ROOT_DIR"*|*uvicorn*app.api.main:app*|*vite*--port*) return 0 ;;
    *) return 1 ;;
  esac
}

stop_pid_gracefully() {
  local name="$1"
  local pid="$2"

  if ! kill -0 "$pid" 2>/dev/null; then
    return 0
  fi

  # 先优雅停止子进程再停止主进程，避免残留 worker/子进程
  pkill -TERM -P "$pid" 2>/dev/null || true
  kill -TERM "$pid" 2>/dev/null || true

  local i=0
  while [ "$i" -lt 20 ]; do
    if ! kill -0 "$pid" 2>/dev/null; then
      ok "已停止 $name (PID $pid)"
      return 0
    fi
    sleep 0.25
    i=$((i + 1))
  done

  warn "$name (PID $pid) 未在 5 秒内退出，强制终止 (SIGKILL)..."
  pkill -KILL -P "$pid" 2>/dev/null || true
  kill -KILL "$pid" 2>/dev/null || true
  sleep 0.2
  ok "已强制停止 $name (PID $pid)"
}

stop_service() {
  local name="$1"
  local pid_file="$2"
  local port="$3"
  local stopped_any=0

  if [ -f "$pid_file" ]; then
    local pid
    pid="$(cat "$pid_file" 2>/dev/null || true)"
    rm -f "$pid_file"
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      stop_pid_gracefully "$name" "$pid"
      stopped_any=1
    fi
  fi

  # 兜底检查端口上是否还有属于本项目的残留进程（例如手动启动或 PID 文件丢失）
  local port_pids
  port_pids="$(lsof -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null || true)"
  if [ -n "$port_pids" ]; then
    for pid in $port_pids; do
      if is_tripstar_pid "$pid"; then
        info "检测到端口 $port 仍有本项目 $name 进程 (PID $pid)，一并停止..."
        stop_pid_gracefully "$name" "$pid"
        stopped_any=1
      else
        warn "端口 $port 由非本项目进程占用 (PID $pid)，未动它"
      fi
    done
  fi

  if [ "$stopped_any" = "0" ]; then
    info "$name 未在运行 (:$port)"
  fi
}

stop_service "前端" "$FRONTEND_PID_FILE" "$FRONTEND_PORT"
stop_service "后端" "$BACKEND_PID_FILE" "$BACKEND_PORT"

# 稍作等待并核验端口是否已释放（顺便排查外部托管工具自动拉起的情况）
sleep 0.3
REMAIN_8000="$(lsof -tiTCP:"$BACKEND_PORT" -sTCP:LISTEN 2>/dev/null || true)"
REMAIN_5173="$(lsof -tiTCP:"$FRONTEND_PORT" -sTCP:LISTEN 2>/dev/null || true)"
if [ -z "$REMAIN_8000" ] && [ -z "$REMAIN_5173" ]; then
  ok "端口 :$BACKEND_PORT 与 :$FRONTEND_PORT 已全部释放"
else
  warn "仍有监听进程 -> :$BACKEND_PORT=${REMAIN_8000:-无} :$FRONTEND_PORT=${REMAIN_5173:-无}（若由 IDE 或其他外部工具自动拉起，请先在对应工具中停止）"
fi
