#!/usr/bin/env bash
# TripStar 容器入口（Dockerfile 会复制为 /usr/local/bin/tripstar-entrypoint 并作为 ENTRYPOINT 调用）
# 镜像内布局：/app/backend（uv 虚拟环境 backend/.venv）、/app/frontend/dist（由后端直接托管）
set -euo pipefail

APP_DIR="${APP_DIR:-/app}"
BIND_HOST="${HOST:-0.0.0.0}"
BIND_PORT="${PORT:-7860}"
GUNICORN_TIMEOUT="${GUNICORN_TIMEOUT:-680}"
GUNICORN_BIN="$APP_DIR/backend/.venv/bin/gunicorn"

if [ ! -x "$GUNICORN_BIN" ]; then
  echo "[ERR] 未找到 gunicorn: $GUNICORN_BIN（请确认镜像已执行 uv sync 并安装 gunicorn）" >&2
  exit 1
fi

echo "🚀 启动 TripStar 容器服务 -> ${BIND_HOST}:${BIND_PORT} (cwd: $APP_DIR/backend)"
cd "$APP_DIR/backend"
exec "$GUNICORN_BIN" app.api.main:app \
  --bind "${BIND_HOST}:${BIND_PORT}" \
  --workers 1 \
  --worker-class uvicorn.workers.UvicornWorker \
  --timeout "$GUNICORN_TIMEOUT" \
  --access-logfile - \
  --error-logfile -
