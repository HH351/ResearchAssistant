-- Mindmap 压测脚本
wrk.method = "POST"
wrk.headers["Content-Type"] = "application/json"
wrk.headers["Cookie"] = "appAccessKey=068686abc1f748d48f7c980cc2f094f7; clientName=easyresearch"

-- 使用计数器生成不同的 paper_id 避免去重
local counter = 0

function request()
    counter = counter + 1
    local paper_id = "test-paper-1764465615-" .. counter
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
