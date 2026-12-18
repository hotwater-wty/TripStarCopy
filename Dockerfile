# syntax=docker/dockerfile:1
# TripStar 单镜像部署：前端构建为静态资源，由 FastAPI 在生产环境托管（同源，无需单独前端容器）

# ================================
# 阶段一：构建前端静态资源
# ================================
FROM node:20-slim AS frontend-builder

WORKDIR /build

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --registry=https://registry.npmmirror.com

COPY frontend/ ./

# 前端构建期变量：API 走同源相对路径；地图 Key 注入 index.html
ARG VITE_AMAP_WEB_JS_KEY=
ARG VITE_AMAP_SECURITY_JS_CODE=
ENV VITE_API_BASE_URL="" \
    VITE_AMAP_WEB_JS_KEY=${VITE_AMAP_WEB_JS_KEY} \
    VITE_AMAP_SECURITY_JS_CODE=${VITE_AMAP_SECURITY_JS_CODE}

# npm run build 会先执行 vue-tsc 类型检查再 vite build
RUN npm run build


# ================================
# 阶段二：运行时镜像（Python 3.12 + uv + Node.js）
# ================================
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_DEFAULT_INDEX=https://mirrors.aliyun.com/pypi/simple/ \
    UV_PYTHON_PREFERENCE=only-system

WORKDIR /app

# Node.js 用于 pyexecjs 执行小红书签名脚本；curl 用于容器健康检查
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl nodejs npm \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv

# 先只复制依赖清单，利用层缓存安装依赖
COPY backend/pyproject.toml backend/uv.lock backend/package.json backend/package-lock.json ./backend/

WORKDIR /app/backend

# 后端 Python 依赖（uv 虚拟环境位于 /app/backend/.venv）与 gunicorn
RUN uv sync --frozen --no-dev \
    && uv pip install --python /app/backend/.venv/bin/python --no-cache gunicorn

# 后端 Node.js 依赖（crypto-js / jsdom，供签名脚本使用）
RUN npm ci --omit=dev --registry=https://registry.npmmirror.com

# 复制后端源码（.dockerignore 已排除 .venv / node_modules / data / tests / 本地 .env）
COPY backend/ ./

# 前端构建产物：FastAPI 在检测到 /app/frontend/dist 时托管 SPA
WORKDIR /app
COPY --from=frontend-builder /build/dist ./frontend/dist

# 启动入口（gunicorn + UvicornWorker），监听 0.0.0.0:7860
COPY scripts/container-entrypoint.sh /usr/local/bin/tripstar-entrypoint
RUN chmod +x /usr/local/bin/tripstar-entrypoint

ENV HOST=0.0.0.0 \
    PORT=7860
EXPOSE 7860

ENTRYPOINT ["tripstar-entrypoint"]
