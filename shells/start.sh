#!/bin/bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PID_DIR="$PROJECT_ROOT/logs"
mkdir -p "$PID_DIR"

# ---------- backend ----------
echo "Starting backend..."
cd "$PROJECT_ROOT/backend"
# 后端只连接本地服务（PG/Redis/VM），清除代理环境变量避免 SOCKS 报错
setsid env -u ALL_PROXY -u all_proxy -u HTTP_PROXY -u http_proxy -u HTTPS_PROXY -u https_proxy \
    nohup /home/lizy/miniconda3/envs/basic/bin/uvicorn app.main:app \
    --host 0.0.0.0 --port 60661 \
    --no-access-log \
    > "$PID_DIR/backend.log" 2>&1 &
BACKEND_PID=$!
echo $BACKEND_PID > "$PID_DIR/backend.pid"
echo "Backend started (PID: $BACKEND_PID) on port 60661"

# ---------- frontend ----------
echo "Starting frontend..."
cd "$PROJECT_ROOT/frontend"
setsid nohup npm run dev \
    > "$PID_DIR/frontend.log" 2>&1 &
FRONTEND_PID=$!
echo $FRONTEND_PID > "$PID_DIR/frontend.pid"
echo "Frontend started (PID: $FRONTEND_PID) on port 60662"

echo ""
echo "Both services started. Use 'bash shells/status.sh' to check status."
