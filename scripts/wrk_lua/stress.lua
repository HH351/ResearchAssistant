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
    io.write("\n")
end
