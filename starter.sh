#!/bin/bash
set -e

# 获取脚本所在目录的绝对路径
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "========================================="
echo "Starting MySQL and Application Services"
echo "========================================="
echo "Working directory: $SCRIPT_DIR"

# 从 .env 文件读取 REDIS_URL (如果存在)
if [ -f "$SCRIPT_DIR/.env" ]; then
    # 只提取 REDIS_URL，忽略注释和其他变量
    REDIS_URL=$(grep -E '^REDIS_URL=' "$SCRIPT_DIR/.env" 2>/dev/null | cut -d'=' -f2- | sed 's/#.*//' | tr -d ' "'"'" || true)
    if [ -n "$REDIS_URL" ]; then
        export REDIS_URL
    fi
fi

echo "[1/5] Starting MySQL service..."
service mysql start

echo "[2/5] Waiting for MySQL to be ready..."
for i in {1..30}; do
    if mysqladmin ping -h localhost --silent 2>/dev/null; then
        echo "MySQL is ready!"
        break
    fi
    echo "Waiting for MySQL... ($i/30)"
    sleep 2
done

if ! mysqladmin ping -h localhost --silent 2>/dev/null; then
    echo "ERROR: MySQL failed to start"
    exit 1
fi

# 清理端口的函数
kill_port() {
    local port=$1
    local pid=$(lsof -t -i:$port 2>/dev/null)
    if [ -n "$pid" ]; then
        echo "Killing process on port $port (PID: $pid)..."
        kill -9 $pid 2>/dev/null || true
        sleep 1
    fi
}

# 3. 清理旧进程
echo "[3/5] Cleaning up old processes..."
kill_port 8066
kill_port 8089
kill_port 8008
kill_port 50001

# 4. 启动应用
echo "[4/5] Starting application..."

# 创建日志目录
mkdir -p "$SCRIPT_DIR/logs"

echo 'Starting search agent on port 8066...'
cd "$SCRIPT_DIR/agents/paperfinder" && \
uvicorn main:app --host 127.0.0.1 --port 8066 >> "$SCRIPT_DIR/logs/search_agent.log" 2>&1 &

echo 'Starting paper idea maker on port 8089...'
cd "$SCRIPT_DIR/agents/paperideamaker" && \
uvicorn api_server:app --host 127.0.0.1 --port 8089 >> "$SCRIPT_DIR/logs/idea_maker.log" 2>&1 &

echo 'Starting summary agent on port 8008...'
cd "$SCRIPT_DIR/agents/paperreader" && \
uvicorn paperreader.api.main:create_app --host 127.0.0.1 --port 8008 >> "$SCRIPT_DIR/logs/summary_agent.log" 2>&1 &

sleep 3

# 根据队列后端决定 worker 数量
# - Redis 队列 (REDIS_URL 已设置): 支持多 worker
# - 内存队列 (REDIS_URL 未设置): 必须单 worker
if [ -n "$REDIS_URL" ]; then
    WORKERS="${UVICORN_WORKERS:-4}"
    echo "[5/5] Starting main on port 50001 with $WORKERS workers (Redis queue enabled)..."
    echo "      Redis: $REDIS_URL"
else
    WORKERS=1
    echo "[5/5] Starting main on port 50001 with 1 worker (Memory queue)..."
    echo "      提示: 设置 REDIS_URL 环境变量以启用多 worker 模式"
fi

cd "$SCRIPT_DIR" && \
exec uvicorn main:app --host 0.0.0.0 --port 50001 --workers $WORKERS >> "$SCRIPT_DIR/logs/main.log" 2>&1
