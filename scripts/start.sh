#!/usr/bin/env bash
# TripStar 一键后台启动脚本（含 .venv 虚拟环境检测/自动创建激活 + 端口就绪等待 + 演示前自检）
# 用法：
#   ./scripts/start.sh            # 后台启动前后端并执行演示前自检
#   ./scripts/start.sh --no-check # 仅启动并等待就绪，跳过演示前自检
#   ./scripts/start.sh --restart  # 先停止旧进程再重新启动

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
VENV_DIR="$BACKEND_DIR/.venv"
VENV_PYTHON="$VENV_DIR/bin/python"

RUN_DIR="$ROOT_DIR/.run"
BACKEND_PID_FILE="$RUN_DIR/backend.pid"
FRONTEND_PID_FILE="$RUN_DIR/frontend.pid"
BACKEND_LOG="$RUN_DIR/backend.log"
FRONTEND_LOG="$RUN_DIR/frontend.log"

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"
RUN_CHECK=1
DO_RESTART=0

for arg in "$@"; do
  case "$arg" in
    --no-check) RUN_CHECK=0 ;;
    --restart)  DO_RESTART=1 ;;
    -h|--help)
      echo "用法: $0 [--restart] [--no-check]"
      echo "  --restart   先停止已运行的前后端，再重新启动"
      echo "  --no-check  启动后不自动执行 scripts/check.sh"
      exit 0
      ;;
    *)
      echo "未知参数: $arg" >&2
      exit 2
      ;;
  esac
done

mkdir -p "$RUN_DIR"

info() { printf "\033[36m[INFO]\033[0m %s\n" "$1"; }
ok()   { printf "\033[32m[OK]\033[0m   %s\n" "$1"; }
warn() { printf "\033[33m[WARN]\033[0m %s\n" "$1"; }
err()  { printf "\033[31m[ERR]\033[0m  %s\n" "$1" >&2; }

if [ "$DO_RESTART" = "1" ]; then
  info "收到 --restart，先停止已有服务..."
  "$SCRIPT_DIR/stop.sh"
fi

# ------------------------------------------------------------------
# 1. 确保 OPENAI_API_KEY 在当前进程环境中可用（兼容非交互终端 / IDE 启动）
# ------------------------------------------------------------------
if [ -z "${OPENAI_API_KEY:-}" ] && command -v zsh >/dev/null 2>&1; then
  LOADED_KEY="$(zsh -ic 'print -r -- "${OPENAI_API_KEY:-}"' 2>/dev/null || true)"
  if [ -n "$LOADED_KEY" ]; then
    export OPENAI_API_KEY="$LOADED_KEY"
    info "已从交互式 zsh 环境自动加载 OPENAI_API_KEY（长度 ${#OPENAI_API_KEY}）"
  fi
fi

if [ -z "${OPENAI_API_KEY:-}" ] && [ -f "$BACKEND_DIR/.env" ] && grep -q '\${OPENAI_API_KEY}' "$BACKEND_DIR/.env"; then
  warn "未检测到环境变量 OPENAI_API_KEY，后端历史回放可用，但现场规划与 AI 问答会报 401。"
fi

# ------------------------------------------------------------------
# 2. 检查并激活 backend/.venv 虚拟环境（杜绝误用系统 Python）
# ------------------------------------------------------------------
ensure_backend_venv() {
  local need_create=0

  if [ ! -x "$VENV_PYTHON" ]; then
    warn "未检测到 ${VENV_DIR}，准备创建 Python 虚拟环境..."
    need_create=1
  elif ! "$VENV_PYTHON" -c "import fastapi, uvicorn, langgraph" >/dev/null 2>&1; then
    warn "检测到 $VENV_DIR 依赖不完整或解释器损坏，准备通过 uv sync 修复..."
    need_create=1
  fi

  if [ "$need_create" = "1" ]; then
    if ! command -v uv >/dev/null 2>&1; then
      err "未找到 uv 命令，无法自动创建 backend/.venv，请先安装 uv。"
      exit 1
    fi
    info "在 backend/ 目录执行 uv sync..."
    (cd "$BACKEND_DIR" && uv sync)
  fi

  # 检查虚拟环境是否已在当前 shell 生效；未生效则显式激活
  local current_py
  current_py="$(command -v python 2>/dev/null || true)"
  if [ "${VIRTUAL_ENV:-}" != "$VENV_DIR" ] || [ "$current_py" != "$VENV_PYTHON" ]; then
    info "backend/.venv 尚未在当前 shell 生效，正在激活虚拟环境..."
    # shellcheck disable=SC1091
    source "$VENV_DIR/bin/activate"
  else
    ok "backend/.venv 已处于激活状态，跳过创建与重复激活"
  fi

  # 二次硬核验：确保激活后解析到的确实是项目 .venv，而非系统 Python
  local active_py
  active_py="$(command -v python 2>/dev/null || true)"
  if [ "$active_py" != "$VENV_PYTHON" ]; then
    err "虚拟环境激活校验失败：期望 ${VENV_PYTHON}，实际 ${active_py}"
    exit 1
  fi
  ok "后端 Python 校验通过: $active_py ($("$VENV_PYTHON" --version 2>&1))"
}

# ------------------------------------------------------------------
# 3. 检查前端依赖 node_modules
# ------------------------------------------------------------------
ensure_frontend_deps() {
  if [ ! -x "$FRONTEND_DIR/node_modules/.bin/vite" ]; then
    if ! command -v npm >/dev/null 2>&1; then
      err "未找到 npm 命令，无法安装前端依赖。"
      exit 1
    fi
    info "未检测到 frontend/node_modules，正在执行 npm install..."
    (cd "$FRONTEND_DIR" && npm install)
  else
    ok "前端依赖已就绪 (frontend/node_modules)"
  fi
}

# ------------------------------------------------------------------
# 4. 端口占用检查工具（识别本项目已有进程 vs 外部端口冲突）
# ------------------------------------------------------------------
port_listener_pid() {
  lsof -tiTCP:"$1" -sTCP:LISTEN 2>/dev/null | head -n 1 || true
}

is_tripstar_pid() {
  local pid="$1"
  local cmd
  cmd="$(ps -p "$pid" -o command= 2>/dev/null || true)"
  case "$cmd" in
    *"$ROOT_DIR"*|*uvicorn*app.api.main:app*|*vite*--port*) return 0 ;;
    *) return 1 ;;
  esac
}

wait_for_http() {
  local name="$1"
  local url="$2"
  local pid="$3"
  local log_file="$4"
  local max_tries="$5"
  local i=0

  while [ "$i" -lt "$max_tries" ]; do
    if ! kill -0 "$pid" 2>/dev/null; then
      err "$name 进程 (PID $pid) 启动后意外退出，最近日志如下："
      tail -n 30 "$log_file" >&2 || true
      exit 1
    fi
    if curl -fsS --max-time 2 --noproxy 'localhost,127.0.0.1' "$url" >/dev/null 2>&1; then
      return 0
    fi
    sleep 0.5
    i=$((i + 1))
  done

  err "$name 在规定时间内未就绪 ($url)，最近日志如下："
  tail -n 30 "$log_file" >&2 || true
  exit 1
}

spawn_detached() {
  local workdir="$1"
  local log_file="$2"
  local pid_file="$3"
  shift 3

  # 通过项目 .venv Python 的 start_new_session=True (setsid) 彻底脱离终端会话，
  # 避免关闭终端或会话结束时 Vite/Uvicorn 被进程组信号误杀（macOS 默认无 setsid 命令）
  "$VENV_PYTHON" - "$workdir" "$log_file" "$pid_file" "$@" <<'PY'
import os, subprocess, sys

workdir, log_file, pid_file = sys.argv[1], sys.argv[2], sys.argv[3]
cmd = sys.argv[4:]
env = os.environ.copy()
# CI=true 禁止 Vite 6 在 stdin EOF 时自动退出，同时保留 SIGTERM 优雅关闭
env.setdefault("CI", "true")

with open(log_file, "wb") as log_fp:
    proc = subprocess.Popen(
        cmd,
        cwd=workdir,
        stdin=subprocess.DEVNULL,
        stdout=log_fp,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        env=env,
    )

with open(pid_file, "w", encoding="utf-8") as pid_fp:
    pid_fp.write(f"{proc.pid}\n")
PY
}

# ------------------------------------------------------------------
# 5. 后台启动后端
# ------------------------------------------------------------------
start_backend() {
  local existing_pid
  existing_pid="$(port_listener_pid "$BACKEND_PORT")"
  if [ -n "$existing_pid" ]; then
    if is_tripstar_pid "$existing_pid"; then
      echo "$existing_pid" > "$BACKEND_PID_FILE"
      ok "后端已在运行 (PID $existing_pid, :$BACKEND_PORT)，跳过重复启动（如需重启请加 --restart）"
      return 0
    else
      err "端口 $BACKEND_PORT 已被其他进程占用 (PID $existing_pid: $(ps -p "$existing_pid" -o command= 2>/dev/null))"
      exit 1
    fi
  fi

  info "正在后台启动后端服务 (:$BACKEND_PORT)..."
  spawn_detached "$BACKEND_DIR" "$BACKEND_LOG" "$BACKEND_PID_FILE" \
    "$VENV_PYTHON" -m uvicorn app.api.main:app --host 0.0.0.0 --port "$BACKEND_PORT"

  local pid
  pid="$(cat "$BACKEND_PID_FILE")"
  wait_for_http "后端" "http://localhost:${BACKEND_PORT}/health" "$pid" "$BACKEND_LOG" 50
  ok "后端启动成功 (PID $pid) -> http://localhost:${BACKEND_PORT}  日志: .run/backend.log"
}

# ------------------------------------------------------------------
# 6. 后台启动前端（直接拉起 vite，避免 npm 包装进程导致停止时残留子进程）
# ------------------------------------------------------------------
start_frontend() {
  local existing_pid
  existing_pid="$(port_listener_pid "$FRONTEND_PORT")"
  if [ -n "$existing_pid" ]; then
    if is_tripstar_pid "$existing_pid"; then
      echo "$existing_pid" > "$FRONTEND_PID_FILE"
      ok "前端已在运行 (PID $existing_pid, :$FRONTEND_PORT)，跳过重复启动（如需重启请加 --restart）"
      return 0
    else
      err "端口 $FRONTEND_PORT 已被其他进程占用 (PID $existing_pid: $(ps -p "$existing_pid" -o command= 2>/dev/null))"
      exit 1
    fi
  fi

  info "正在后台启动前端服务 (:$FRONTEND_PORT)..."
  spawn_detached "$FRONTEND_DIR" "$FRONTEND_LOG" "$FRONTEND_PID_FILE" \
    "$FRONTEND_DIR/node_modules/.bin/vite" --host 0.0.0.0 --port "$FRONTEND_PORT"

  local pid
  pid="$(cat "$FRONTEND_PID_FILE")"
  wait_for_http "前端" "http://localhost:${FRONTEND_PORT}/" "$pid" "$FRONTEND_LOG" 40
  ok "前端启动成功 (PID $pid) -> http://localhost:${FRONTEND_PORT}  日志: .run/frontend.log"
}

ensure_backend_venv
ensure_frontend_deps
start_backend
start_frontend

if [ "$RUN_CHECK" = "1" ]; then
  echo ""
  BACKEND_PORT="$BACKEND_PORT" FRONTEND_PORT="$FRONTEND_PORT" "$SCRIPT_DIR/check.sh"
fi

echo ""
info "常用运维命令："
echo "  查看后端日志: tail -f $BACKEND_LOG"
echo "  查看前端日志: tail -f $FRONTEND_LOG"
echo "  单独跑自检  : ./scripts/check.sh [--with-llm]"
echo "  一键停止服务: ./scripts/stop.sh"
