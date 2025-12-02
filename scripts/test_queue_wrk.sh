#!/bin/bash
#
# Task Queue 并发压力测试脚本
# 使用 wrk 进行 HTTP 压测
#
# 用法:
#   ./scripts/test_queue_wrk.sh [endpoint] [connections] [duration]
#
# 示例:
#   ./scripts/test_queue_wrk.sh mindmap 10 10s
#   ./scripts/test_queue_wrk.sh search 20 30s
#   ./scripts/test_queue_wrk.sh idea 5 15s
#

set -e

# ============================================
# 配置参数 (适配 starter.sh 启动方式)
# ============================================
# 主应用端口: 50001 (starter.sh 默认)
# 开发模式端口: 8000 (python main.py 直接运行)
BASE_URL="${BASE_URL:-http://localhost:50001}"

# Bohrium 平台认证信息
APP_ACCESS_KEY="${APP_ACCESS_KEY:-068686abc1f748d48f7c980cc2f094f7}"
CLIENT_NAME="${CLIENT_NAME:-easyresearch}"
AUTH_COOKIE="appAccessKey=${APP_ACCESS_KEY}; clientName=${CLIENT_NAME}"

# 测试用参数
PAPER_ID="${PAPER_ID:-test-paper-$(date +%s)}"

# 默认参数
ENDPOINT="${1:-mindmap}"
CONNECTIONS="${2:-10}"
DURATION="${3:-10s}"
THREADS="${THREADS:-2}"

# 服务端口参考 (来自 starter.sh):
#   Main App:      50001
#   Search Agent:  8066
#   Idea Maker:    8089
#   Summary Agent: 8008

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# ============================================
# Lua 脚本目录
# ============================================
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LUA_DIR="${SCRIPT_DIR}/wrk_lua"
mkdir -p "$LUA_DIR"

# ============================================
# 生成 Lua 脚本
# ============================================
generate_mindmap_lua() {
    cat > "${LUA_DIR}/mindmap.lua" << EOF
-- Mindmap 压测脚本
wrk.method = "POST"
wrk.headers["Content-Type"] = "application/json"
wrk.headers["Cookie"] = "${AUTH_COOKIE}"

-- 使用计数器生成不同的 paper_id 避免去重
local counter = 0

function request()
    counter = counter + 1
    local paper_id = "${PAPER_ID}-" .. counter
    wrk.body = '{"paper_id":"' .. paper_id .. '"}'
    return wrk.format(nil, "/api/mindmap/parse")
end

function response(status, headers, body)
    if status == 503 then
        -- 队列满，记录
        io.write("Q")
    elseif status == 200 or status == 202 then
        io.write(".")
    else
        io.write("E")
    end
end

function done(summary, latency, requests)
    io.write("\n")
end
EOF
}

generate_search_lua() {
    cat > "${LUA_DIR}/search.lua" << EOF
-- Search 压测脚本
wrk.method = "POST"
wrk.headers["Content-Type"] = "application/json"
wrk.headers["Cookie"] = "${AUTH_COOKIE}"

local queries = {
    "machine learning optimization",
    "deep neural networks",
    "natural language processing",
    "computer vision recognition",
    "reinforcement learning algorithms"
}
local counter = 0

function request()
    counter = counter + 1
    local query = queries[(counter % #queries) + 1] .. " " .. counter
    wrk.body = '{"query":"' .. query .. '","limit":10}'
    return wrk.format(nil, "/api/v1/search/tasks")
end

function response(status, headers, body)
    if status == 503 then
        io.write("Q")
    elseif status == 200 or status == 202 then
        io.write(".")
    else
        io.write("E")
    end
end

function done(summary, latency, requests)
    io.write("\n")
end
EOF
}

generate_idea_lua() {
    cat > "${LUA_DIR}/idea.lua" << EOF
-- Idea 压测脚本
wrk.method = "POST"
wrk.headers["Content-Type"] = "application/json"
wrk.headers["Cookie"] = "${AUTH_COOKIE}"

local counter = 0

function request()
    counter = counter + 1
    local paper_id = "${PAPER_ID}-" .. counter
    wrk.body = '{"paper_id":"' .. paper_id .. '","constraints":"test constraint ' .. counter .. '"}'
    return wrk.format(nil, "/api/ideas/generate")
end

function response(status, headers, body)
    if status == 503 then
        io.write("Q")
    elseif status == 200 or status == 202 then
        io.write(".")
    else
        io.write("E")
    end
end

function done(summary, latency, requests)
    io.write("\n")
end
EOF
}

generate_queue_stats_lua() {
    cat > "${LUA_DIR}/queue_stats.lua" << EOF
-- Queue Stats 查询脚本 (公开端点，无需认证)
wrk.method = "GET"

function request()
    return wrk.format(nil, "/api/queue/stats")
end
EOF
}

generate_stress_lua() {
    cat > "${LUA_DIR}/stress.lua" << EOF
-- 队列压测脚本 (使用模拟端点，无需真实 paper_id)
wrk.method = "POST"
wrk.headers["Content-Type"] = "application/json"

local counter = 0

function request()
    counter = counter + 1
    local task_id = "stress-" .. counter
    -- delay_ms 模拟处理延迟，可调整以测试不同负载
    wrk.body = '{"task_id":"' .. task_id .. '","delay_ms":100}'
    return wrk.format(nil, "/api/queue/stress-test")
end

function response(status, headers, body)
    if status == 503 then
        io.write("Q")  -- 队列满
    elseif status == 200 or status == 202 then
        io.write(".")  -- 成功
    else
        io.write("E")  -- 错误
    end
end

function done(summary, latency, requests)
    io.write("\\n")
end
EOF
}

# ============================================
# 辅助函数
# ============================================
print_header() {
    echo -e "\n${BLUE}============================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}============================================${NC}\n"
}

print_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

check_server() {
    print_info "检查服务器状态..."
    if curl -s "${BASE_URL}/health" > /dev/null 2>&1; then
        print_info "服务器运行正常: ${BASE_URL}"
    else
        print_error "无法连接服务器: ${BASE_URL}"
        exit 1
    fi
}

check_queue_status() {
    print_info "当前队列状态:"
    # /api/queue/stats 是公开端点，不需要认证
    curl -s "${BASE_URL}/api/queue/stats" | python3 -m json.tool 2>/dev/null || echo "(无法解析或队列未启用)"
}

check_queue_health() {
    print_info "队列健康状态:"
    curl -s "${BASE_URL}/api/queue/health" | python3 -m json.tool 2>/dev/null || echo "(无法解析)"
}

# ============================================
# 主测试函数
# ============================================
run_test() {
    local endpoint=$1
    local lua_file="${LUA_DIR}/${endpoint}.lua"

    print_header "Task Queue 压力测试 - ${endpoint^^}"

    echo -e "配置参数:"
    echo -e "  - 服务器: ${BASE_URL}"
    echo -e "  - 认证: appAccessKey=${APP_ACCESS_KEY:0:8}..."
    echo -e "  - 端点: ${endpoint}"
    echo -e "  - 连接数: ${CONNECTIONS}"
    echo -e "  - 线程数: ${THREADS}"
    echo -e "  - 持续时间: ${DURATION}"
    echo ""

    # 检查服务器
    check_server

    # 测试前队列状态
    echo ""
    print_info "测试前队列状态:"
    check_queue_status

    # 生成对应的 Lua 脚本
    case $endpoint in
        mindmap)
            generate_mindmap_lua
            ;;
        search)
            generate_search_lua
            ;;
        idea)
            generate_idea_lua
            ;;
        stress)
            generate_stress_lua
            ;;
        *)
            print_error "未知端点: ${endpoint}"
            echo "支持的端点: mindmap, search, idea, stress"
            exit 1
            ;;
    esac

    # 运行 wrk 测试
    echo ""
    print_header "开始压测 (. = 成功, Q = 队列满, E = 错误)"

    wrk -t${THREADS} -c${CONNECTIONS} -d${DURATION} \
        -s "${lua_file}" \
        "${BASE_URL}" \
        --latency

    # 测试后队列状态
    echo ""
    print_info "测试后队列状态:"
    check_queue_status
}

# ============================================
# 批量测试
# ============================================
run_all_tests() {
    print_header "运行全部端点测试"

    for ep in mindmap search idea; do
        echo ""
        print_info "测试 ${ep} 端点..."
        ENDPOINT=$ep CONNECTIONS=5 DURATION=5s run_test $ep
        sleep 2
    done

    print_header "全部测试完成"
}

# ============================================
# 渐进式压力测试
# ============================================
run_progressive_test() {
    local endpoint="${1:-mindmap}"

    print_header "渐进式压力测试 - ${endpoint^^}"

    for conn in 2 5 10 20 50; do
        echo ""
        print_info "连接数: ${conn}"
        CONNECTIONS=$conn DURATION=5s run_test $endpoint
        sleep 3
    done

    print_header "渐进式测试完成"
}

# ============================================
# 帮助信息
# ============================================
show_help() {
    cat << EOF
Task Queue 并发压力测试脚本

用法:
    $0 [命令] [参数...]

命令:
    stress [连接数] [持续时间]    ★推荐★ 队列压测 (模拟端点，无需真实数据)
    mindmap [连接数] [持续时间]   测试思维导图端点 (需要真实 paper_id)
    search [连接数] [持续时间]    测试搜索端点
    idea [连接数] [持续时间]      测试想法生成端点 (需要真实 paper_id)
    all                          测试全部端点
    progressive [端点]           渐进式压力测试
    status                       查看队列状态
    help                         显示此帮助

示例:
    $0 stress 10 10s            # ★推荐★ 10连接压测队列系统 10秒
    $0 mindmap 10 10s           # 10连接测试mindmap (需设置 PAPER_ID)
    $0 search 20 30s            # 20连接测试search
    $0 all                      # 测试全部端点
    $0 progressive stress       # 渐进式压测队列
    $0 status                   # 查看队列状态

环境变量:
    BASE_URL        服务器地址 (默认: http://localhost:50001)
    APP_ACCESS_KEY  Bohrium appAccessKey (已内置默认值)
    CLIENT_NAME     Bohrium clientName (默认: easyresearch)
    PAPER_ID        测试论文ID前缀 (默认: test-paper-时间戳)
    THREADS         wrk线程数 (默认: 2)

注意:
    - starter.sh 启动时主应用运行在 50001 端口 (需 --workers 1)
    - 开发模式 (python main.py) 运行在 8000 端口
    - 如需测试开发模式: BASE_URL=http://localhost:8000 $0 mindmap

输出说明:
    . = 请求成功 (200/202)
    Q = 队列已满 (503)
    E = 其他错误

EOF
}

# ============================================
# 主入口
# ============================================
case "${1:-help}" in
    mindmap|search|idea|stress)
        run_test "$1"
        ;;
    all)
        run_all_tests
        ;;
    progressive)
        run_progressive_test "${2:-mindmap}"
        ;;
    status)
        check_server
        check_queue_health
        check_queue_status
        ;;
    help|--help|-h)
        show_help
        ;;
    *)
        print_error "未知命令: $1"
        show_help
        exit 1
        ;;
esac
