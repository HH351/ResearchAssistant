#!/bin/bash
set -e

echo "========================================="
echo "Starting MySQL and Application Services"
echo "========================================="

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

# 3. 启动应用
echo "[5/5] Starting application..."

echo 'Starting search agent on port 8066...' && \
cd /opt/easy_research/agents/paperfinder && \
uvicorn main:app --host 127.0.0.1 --port 8066 &

echo 'Starting paper idea maker on port 8089...' && \
cd /opt/easy_research/agents/paperideamaker && \
uvicorn api_server:app --host 127.0.0.1 --port 8089 &

echo 'Starting summary agent on port 8008...' && \
cd /opt/easy_research/agents/paperreader && \
uvicorn paperreader.api.main:create_app --host 127.0.0.1 --port 8008 &

sleep 3 && \
echo 'Starting main on port 50001...' && \
cd /opt/easy_research && \
uvicorn main:app --host 0.0.0.0 --port 50001