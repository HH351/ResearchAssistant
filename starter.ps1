# starter.ps1  放在 easy_research 目录下
# 先在 VSCode 终端里激活虚拟环境：
#   .\.venv\Scripts\Activate.ps1
# 再执行：
#   .\starter.ps1

$ErrorActionPreference = 'Stop'

# 脚本所在目录 = 项目根目录（和 agents 同一层）
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

Write-Host "========================================="
Write-Host "Starting MySQL and Application Services"
Write-Host "========================================="
Write-Host "Working directory: $ScriptDir"

# ---------- 函数：清理端口 ----------
function Stop-Port {
    param(
        [int]$Port
    )

    $procIds = netstat -aon |
        Select-String ":$Port\s" |
        ForEach-Object {
            ($_ -split "\s+")[-1]
        } |
        Sort-Object -Unique

    if ($procIds) {
        foreach ($procId in $procIds) {
            Write-Host "Killing process on port $Port (PID: $procId)..."
            try {
                Stop-Process -Id $procId -Force -ErrorAction Stop
            } catch {
                Write-Warning "Failed to stop PID $procId : $_"
            }
        }
        Start-Sleep -Seconds 1
    }
    else {
        Write-Host "No process found on port $Port."
    }
}

# ---------- 1. 启动 MySQL（尽力而为） ----------
Write-Host "[1/5] Starting MySQL service..."
try {
    # 你可以按自己实际的服务名改：MySQL / MySQL80
    Start-Service -Name "MySQL" -ErrorAction Stop
    Write-Host "MySQL service started."
}
catch {

   
    Write-Warning "无法通过脚本启动 MySQL，可能已经在运行或服务名不同：$($_.Exception.Message)"
    
}

# ---------- 2. 等待 MySQL 就绪 ----------
Write-Host "[2/5] Waiting for MySQL to be ready..."
$mysqlReady = $false
for ($i = 1; $i -le 30; $i++) {
    try {
        & mysqladmin ping -h 127.0.0.1 --silent 2>$null
        if ($LASTEXITCODE -eq 0) {
            Write-Host "MySQL is ready!"
            $mysqlReady = $true
            break
        }
    }
    catch {
        # 忽略异常，继续重试
    }
    Write-Host "Waiting for MySQL... ($i/30)"
    Start-Sleep -Seconds 2
}

if (-not $mysqlReady) {
    Write-Error "ERROR: MySQL failed to start or is not reachable."
    exit 1
}

# ---------- 3. 清理端口 ----------
Write-Host "[3/5] Cleaning up old processes..."
Stop-Port 8066
Stop-Port 8089
Stop-Port 8008
Stop-Port 50001

# ---------- 4. 启动应用 ----------
Write-Host "[4/5] Starting application..."

# 确保使用当前 venv 里的 uvicorn
$env:PYTHONUNBUFFERED = "1"

# search agent on 8066
Start-Process -NoNewWindow `
    -FilePath "uvicorn" `
    -ArgumentList "main:app","--host","127.0.0.1","--port","8066" `
    -WorkingDirectory (Join-Path $ScriptDir "agents\paperfinder")

# idea maker on 8089
Start-Process -NoNewWindow `
    -FilePath "uvicorn" `
    -ArgumentList "api_server:app","--host","127.0.0.1","--port","8089" `
    -WorkingDirectory (Join-Path $ScriptDir "agents\paperideamaker")

# summary agent on 8008
Start-Process -NoNewWindow `
    -FilePath "uvicorn" `
    -ArgumentList "paperreader.api.main:create_app","--host","127.0.0.1","--port","8008" `
    -WorkingDirectory (Join-Path $ScriptDir "agents\paperreader")

Start-Sleep -Seconds 3

# main app on 50001（日志先不重定向，直接看终端输出）
Start-Process -NoNewWindow `
    -FilePath "uvicorn" `
    -ArgumentList "main:app","--host","0.0.0.0","--port","50001","--workers","4" `
    -WorkingDirectory $ScriptDir

Write-Host "All services started!"
