# TripStar 运维脚本

所有可执行脚本统一放在本目录，根目录不再保留脚本。

| 脚本 | 用途 | 常用命令 |
|---|---|---|
| `start.sh` | 后台启动后端 (:8000) 与前端 Vite (:5173)，自动校验 `.venv` / `node_modules`，就绪后默认执行 `check.sh` | `./scripts/start.sh`、`./scripts/start.sh --restart`、`./scripts/start.sh --no-check` |
| `stop.sh` | 按 `.run/*.pid` 优雅停止前后端并核验端口释放 | `./scripts/stop.sh` |
| `check.sh` | 只读自检：环境与锁文件、服务健康、运行时配置脱敏核验、历史计划、高德天气/图片代理连通性 | `./scripts/check.sh`、`./scripts/check.sh --with-llm`（额外发 1 次真实问答） |
| `container-entrypoint.sh` | Docker 镜像入口（gunicorn + uvicorn worker，默认 `0.0.0.0:7860`），由 `Dockerfile` 复制到镜像内调用 | 容器内自动执行 |

约定：

- 运行态文件（PID、日志）统一写入根目录 `.run/`（已忽略）：`backend.log`、`frontend.log`、`backend.pid`、`frontend.pid`。
- 端口可用环境变量覆盖：`BACKEND_PORT`、`FRONTEND_PORT`。
- `start.sh` 会在交互式 zsh 中尝试加载 `OPENAI_API_KEY`（兼容 `backend/.env` 使用 `${OPENAI_API_KEY}` 的情况）。
- 首次运行或换机器时，先确认 `backend/.env`、`frontend/.env` 已按各自的 `.env.example` 填好；也可以启动后在页面右上角「设置」里修改运行时配置。
