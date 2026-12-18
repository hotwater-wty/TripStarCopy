#!/usr/bin/env bash
# TripStar 演示前自检脚本（只读，不修改配置、不消耗 LLM 额度）
# 用法：
#   ./scripts/check.sh            # 标准自检（环境 / 服务 / 历史数据 / 高德连通性）
#   ./scripts/check.sh --with-llm # 额外发 1 次轻量 AI 问答，验证大模型 Key 实时可用

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
VENV_DIR="$BACKEND_DIR/.venv"
VENV_PYTHON="$VENV_DIR/bin/python"

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"
BACKEND_URL="http://localhost:${BACKEND_PORT}"
FRONTEND_URL="http://localhost:${FRONTEND_PORT}"
CHECK_LLM=0

for arg in "$@"; do
  case "$arg" in
    --with-llm) CHECK_LLM=1 ;;
    -h|--help)
      echo "用法: $0 [--with-llm]"
      echo "  --with-llm  额外调用一次 /api/chat/ask 验证大模型实时可用"
      exit 0
      ;;
    *)
      echo "未知参数: $arg" >&2
      exit 2
      ;;
  esac
done

PASS_COUNT=0
WARN_COUNT=0
FAIL_COUNT=0

ok()   { PASS_COUNT=$((PASS_COUNT + 1)); printf "  \033[32m[PASS]\033[0m %s\n" "$1"; }
warn() { WARN_COUNT=$((WARN_COUNT + 1)); printf "  \033[33m[WARN]\033[0m %s\n" "$1"; }
fail() { FAIL_COUNT=$((FAIL_COUNT + 1)); printf "  \033[31m[FAIL]\033[0m %s\n" "$1"; }

CURL_LOCAL=(curl -fsS --max-time 8 --noproxy 'localhost,127.0.0.1')

# 优先用项目 .venv 中的 Python 解析 JSON，避免强依赖 jq
JSON_PY="python3"
if [ -x "$VENV_PYTHON" ]; then
  JSON_PY="$VENV_PYTHON"
fi

echo "=========================================="
echo " TripStar 演示前自检"
echo "=========================================="

echo ""
echo "1) 本地环境与配置"
if [ -x "$VENV_PYTHON" ] && "$VENV_PYTHON" -c "import fastapi, uvicorn, langgraph" >/dev/null 2>&1; then
  PY_VER="$("$VENV_PYTHON" --version 2>&1)"
  ok "后端虚拟环境就绪: $VENV_PYTHON ($PY_VER)"
else
  fail "后端虚拟环境不可用或依赖不全: ${VENV_PYTHON}（请运行 ./scripts/start.sh 自动修复）"
fi

if [ -f "$BACKEND_DIR/.env" ]; then
  ok "backend/.env 存在"
else
  fail "缺少 backend/.env"
fi

if [ -f "$FRONTEND_DIR/.env" ]; then
  ok "frontend/.env 存在"
else
  fail "缺少 frontend/.env"
fi

if [ -f "$BACKEND_DIR/runtime_settings.json" ]; then
  fail "检测到 backend/runtime_settings.json（会覆盖 .env），请删除后重启后端"
else
  ok "无 runtime_settings.json 配置污染"
fi

# 检查 OPENAI_API_KEY（当前环境或交互式 zsh 中是否已导出，不打印明文）
EFFECTIVE_KEY="${OPENAI_API_KEY:-}"
if [ -z "$EFFECTIVE_KEY" ] && command -v zsh >/dev/null 2>&1; then
  EFFECTIVE_KEY="$(zsh -ic 'print -r -- "${OPENAI_API_KEY:-}"' 2>/dev/null || true)"
fi
if [ -n "$EFFECTIVE_KEY" ]; then
  ok "Shell OPENAI_API_KEY 已导出（长度 ${#EFFECTIVE_KEY}）"
else
  warn "Shell 未检测到 OPENAI_API_KEY（若 backend/.env 使用 \${OPENAI_API_KEY} 将导致 AI 报 401）"
fi

echo ""
echo "2) 前后端服务健康检查"
if HEALTH_JSON="$("${CURL_LOCAL[@]}" "$BACKEND_URL/health" 2>/dev/null)"; then
  SERVICE_INFO="$("$JSON_PY" - "$HEALTH_JSON" <<'PY' 2>/dev/null || echo "healthy"
import sys, json
d = json.loads(sys.argv[1])
print(f"{d.get('service', 'TripStar')} v{d.get('version', '?')}")
PY
)"
  ok "后端 :${BACKEND_PORT} /health 200 ($SERVICE_INFO)"
else
  fail "后端 :${BACKEND_PORT} 不可达（请先运行 ./scripts/start.sh）"
fi

if "${CURL_LOCAL[@]}" "$BACKEND_URL/api/trip/health" >/dev/null 2>&1; then
  ok "后端 /api/trip/health 200"
else
  fail "后端 /api/trip/health 不可达"
fi

if "${CURL_LOCAL[@]}" "$BACKEND_URL/api/map/health" >/dev/null 2>&1; then
  ok "后端 /api/map/health 200"
else
  fail "后端 /api/map/health 不可达"
fi

if FRONT_CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 --noproxy 'localhost,127.0.0.1' "$FRONTEND_URL/" 2>/dev/null)" && [ "$FRONT_CODE" = "200" ]; then
  ok "前端 :${FRONTEND_PORT} 访问正常 (HTTP 200)"
else
  fail "前端 :${FRONTEND_PORT} 不可达 (HTTP ${FRONT_CODE:-ERR})"
fi

echo ""
echo "3) 运行时配置与密钥装载（脱敏核验）"
if SETTINGS_JSON="$("${CURL_LOCAL[@]}" "$BACKEND_URL/api/settings" 2>/dev/null)"; then
  SETTINGS_REPORT="$("$JSON_PY" - "$SETTINGS_JSON" <<'PY'
import sys, json
d = (json.loads(sys.argv[1]) or {}).get("data") or {}
has_key = bool(d.get("has_openai_api_key"))
base_url = d.get("openai_base_url") or ""
model = d.get("openai_model") or ""
has_amap = bool(d.get("has_vite_amap_web_key"))
has_xhs = bool(d.get("has_xhs_cookie"))
print(f"{int(has_key)}|{len(base_url)}|{base_url.startswith('https://')}|{model}|{int(has_amap)}|{int(has_xhs)}")
PY
)"
  IFS='|' read -r HAS_KEY URL_LEN URL_HTTPS MODEL_NAME HAS_AMAP HAS_XHS <<< "$SETTINGS_REPORT"
  if [ "$HAS_KEY" = "1" ] && [ "$URL_HTTPS" = "True" ] && [ -n "$MODEL_NAME" ]; then
    ok "LLM 运行时配置已加载: model=$MODEL_NAME, base_url_len=$URL_LEN, api_key=已装载"
  else
    fail "LLM 运行时配置不完整: api_key=$HAS_KEY, base_url_https=$URL_HTTPS, model=${MODEL_NAME:-空}"
  fi
  if [ "$HAS_AMAP" = "1" ]; then
    ok "高德 Web 服务 Key 已装载"
  else
    fail "高德 Web 服务 Key 未装载"
  fi
  if [ "$HAS_XHS" = "1" ]; then
    ok "小红书 Cookie 已配置（失效时会自动静默降级高德 POI）"
  else
    warn "未配置小红书 Cookie（将默认走高德 POI 无 Cookie 模式）"
  fi
else
  fail "无法获取 /api/settings"
fi

echo ""
echo "4) 演示兜底数据 & 高德外网连通性"
if HIST_JSON="$("${CURL_LOCAL[@]}" "$BACKEND_URL/api/trip/history?limit=8" 2>/dev/null)"; then
  HIST_SUMMARY="$("$JSON_PY" - "$HIST_JSON" <<'PY'
import sys, json
items = (json.loads(sys.argv[1]) or {}).get("items") or []
labels = [f"{i.get('plan_id')}({i.get('city')},{i.get('travel_days')}天)" for i in items]
print(f"{len(items)}|{', '.join(labels)}")
PY
)"
  IFS='|' read -r HIST_CNT HIST_LABELS <<< "$HIST_SUMMARY"
  if [ "${HIST_CNT:-0}" -ge 1 ]; then
    ok "已落盘历史计划 ${HIST_CNT} 条: $HIST_LABELS"
  else
    warn "历史计划为空（建议演示前至少预生成 1 条行程作为回放兜底）"
  fi
else
  fail "无法获取历史计划列表"
fi

if WEATHER_JSON="$("${CURL_LOCAL[@]}" "$BACKEND_URL/api/map/weather?city=%E5%8C%97%E4%BA%AC" 2>/dev/null)"; then
  W_OK="$("$JSON_PY" -c 'import sys,json; d=json.loads(sys.argv[1]); print("1" if d.get("success") else "0")' "$WEATHER_JSON" 2>/dev/null || echo "0")"
  if [ "$W_OK" = "1" ]; then
    ok "高德天气接口在线（北京实时预报正常）"
  else
    warn "高德天气接口返回非成功状态（可能是 QPS 限流或网络波动，历史回放不受影响）"
  fi
else
  warn "高德天气接口请求失败（可能是外网受限，历史回放不受影响）"
fi

if IMG_CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 --noproxy 'localhost,127.0.0.1' "$BACKEND_URL/api/poi/image?name=%E6%95%85%E5%AE%AB" 2>/dev/null)" && [ "$IMG_CODE" = "200" ]; then
  ok "景点图片代理接口正常 (/api/poi/image HTTP 200)"
else
  warn "景点图片代理接口异常 (HTTP ${IMG_CODE:-ERR})"
fi

if [ "$CHECK_LLM" = "1" ]; then
  echo ""
  echo "5) 实时大模型探活（--with-llm）"
  if LLM_RES="$("$JSON_PY" - "$BACKEND_URL" <<'PY'
import sys, json, time, urllib.request
url = sys.argv[1] + "/api/chat/ask"
payload = json.dumps({
    "message": "只回复OK两个字母",
    "trip_plan": {"city": "北京", "start_date": "2026-12-22", "end_date": "2026-12-22", "days": []},
    "history": []
}).encode("utf-8")
req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
t0 = time.time()
with opener.open(req, timeout=25) as r:
    d = json.loads(r.read().decode("utf-8"))
dt = time.time() - t0
if d.get("success") and d.get("reply"):
    print(f"OK|{dt:.2f}s|{d['reply'].strip()[:40]}")
else:
    print(f"FAIL|{dt:.2f}s|{d}")
PY
  )"; then
    IFS='|' read -r L_STATUS L_TIME L_REPLY <<< "$LLM_RES"
    if [ "${L_STATUS:-}" = "OK" ]; then
      ok "大模型实时问答连通正常（耗时 ${L_TIME:-?}，回复: ${L_REPLY:-}）"
    else
      fail "大模型实时问答返回失败: ${L_REPLY:-$LLM_RES}"
    fi
  else
    fail "大模型实时问答请求异常（请检查 Key 余额/网络与 .run/backend.log）"
  fi
fi

echo ""
echo "=========================================="
echo " 自检汇总: PASS=$PASS_COUNT | WARN=$WARN_COUNT | FAIL=$FAIL_COUNT"
echo " 演示入口: $FRONTEND_URL  (务必用 localhost，建议无痕窗口)"
echo " API 文档: $BACKEND_URL/docs"
echo "=========================================="

if [ "$FAIL_COUNT" -gt 0 ]; then
  exit 1
fi
