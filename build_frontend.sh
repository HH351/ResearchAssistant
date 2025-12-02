#!/bin/bash
# 前端编译脚本：将 frontend/ 编译到 static/

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRONTEND_DIR="$SCRIPT_DIR/frontend"
STATIC_DIR="$SCRIPT_DIR/static"

echo "=== 开始编译前端 ==="
echo "Frontend目录: $FRONTEND_DIR"
echo "输出目录: $STATIC_DIR"

# 进入前端目录
cd "$FRONTEND_DIR"

# 安装依赖（如果需要）
echo ">>> 检查并安装依赖..."
pnpm install --prefer-offline

# 清理旧的vite缓存
if [ -d "node_modules/.vite-temp" ]; then
    rm -rf node_modules/.vite-temp
fi

# 执行TypeScript编译检查
echo ">>> TypeScript编译检查..."
pnpm exec tsc -b

# 构建生产版本
echo ">>> 构建生产版本..."
BUILD_MODE=prod pnpm exec vite build

# 清理旧的static目录内容
echo ">>> 清理旧的static目录..."
rm -rf "$STATIC_DIR/assets"
rm -f "$STATIC_DIR/index.html"

# 复制构建结果到static目录
echo ">>> 复制构建结果到static目录..."
cp -r "$FRONTEND_DIR/dist/"* "$STATIC_DIR/"

echo "=== 前端编译完成 ==="
echo "输出位置: $STATIC_DIR"
