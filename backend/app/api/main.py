"""FastAPI 主应用（使用现代 lifespan 生命周期管理）"""

import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

# 强制 stdout/stderr 使用 UTF-8，防止非 UTF-8 控制台输出中文时崩溃
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from ..config import get_settings, print_config, validate_config
from .routes import chat, map as map_routes, memory_routes, poi, settings as settings_routes, trip

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """FastAPI 现代生命周期钩子（替代已弃用的 @app.on_event）。"""
    print("\n" + "=" * 60)
    print(f"🚀 {settings.app_name} v{settings.app_version}")
    print("=" * 60)

    print_config()

    try:
        validate_config()
        print("\n✅ 配置验证通过")
    except ValueError as e:
        print(f"\n❌ 配置验证失败:\n{e}")
        print("\n请检查环境变量配置；本地开发可通过 .env 提供，Docker 部署请通过容器环境变量提供")
        raise

    print("\n" + "=" * 60)
    print("📚 API文档: http://localhost:8000/docs")
    print("📖 ReDoc文档: http://localhost:8000/redoc")
    print("=" * 60 + "\n")

    try:
        yield
    finally:
        print("\n" + "=" * 60)
        print("👋 应用正在关闭...")
        print("=" * 60 + "\n")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="基于 LangChain 1.5 + LangGraph 1.2 + MCP 的智能旅行规划助手 API",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)


@app.middleware("http")
async def intercept_proxy_path(request: Request, call_next):
    """兼容云部署或代理在路径前拼接动态前缀的场景（如 /xxx/api/trip/plan -> /api/trip/plan）。"""
    path = request.scope.get("path", "")
    if "/api/" in path and not path.startswith("/api/"):
        api_index = path.find("/api/")
        request.scope["path"] = path[api_index:]

    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_cors_origins_list(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(trip.router, prefix="/api")
app.include_router(poi.router, prefix="/api")
app.include_router(map_routes.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(settings_routes.router, prefix="/api")
app.include_router(memory_routes.router, prefix="/api")


@app.get("/")
async def root():
    """根路径 - 生产环境返回前端页面，开发环境返回 API 信息。"""
    dist_index = Path(__file__).resolve().parent.parent.parent.parent / "frontend" / "dist" / "index.html"
    if dist_index.exists():
        return FileResponse(str(dist_index))
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "docs": "/docs",
        "redoc": "/redoc",
    }


@app.get("/health")
async def health():
    """健康检查。"""
    return {
        "status": "healthy",
        "service": settings.app_name,
        "version": settings.app_version,
    }


# 挂载前端静态文件（生产环境构建产物存在时）
_frontend_dist = Path(__file__).resolve().parent.parent.parent.parent / "frontend" / "dist"
if _frontend_dist.exists():
    _assets_dir = _frontend_dist / "assets"
    if _assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="assets")
    _dist_root = _frontend_dist.resolve()

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        """SPA 前端路由 fallback。"""
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")

        candidate = (_dist_root / full_path).resolve()
        if candidate.is_file() and candidate.is_relative_to(_dist_root):
            return FileResponse(str(candidate))
        return FileResponse(str(_dist_root / "index.html"))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.api.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
    )
