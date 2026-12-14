# 脱机启动 v3 实验重跑。与 Cursor / 网络无关：关掉 IDE、断网、SSH 掉线都不会停。
# 用法:
#   .\run_rerun_v3.ps1                  # 从断点继续跑全部未完成阶段
#   .\run_rerun_v3.ps1 -Only main,prune # 只跑指定阶段
#   .\run_rerun_v3.ps1 -Status          # 只看进度，不启动
#   .\run_rerun_v3.ps1 -Stop            # 结束正在跑的编排进程
# 日志: output\rerun_v3\orchestrator.log
# 进度: py -3 -u -m tools.rerun_v3 status

param(
    [string]$Only = "",
    [switch]$Status,
    [switch]$Stop
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUNBUFFERED = "1"

$RunDir = Join-Path $Root "output\rerun_v3"
New-Item -ItemType Directory -Force -Path $RunDir | Out-Null
$PidFile = Join-Path $RunDir "orchestrator.pid"
$LogFile = Join-Path $RunDir "orchestrator.log"

if ($Status) {
    py -3 -u -m tools.rerun_v3 status
    if (Test-Path $PidFile) {
        $orchPid = [int](Get-Content $PidFile -Raw).Trim()
        $p = Get-Process -Id $orchPid -ErrorAction SilentlyContinue
        if ($p) {
            Write-Host "编排进程在跑: PID=$orchPid  Started=$($p.StartTime)"
        } else {
            Write-Host "PID 文件在但进程已退出 (PID=$orchPid)"
        }
    } else {
        Write-Host "当前没有记录中的编排进程"
    }
    return
}

if ($Stop) {
    if (Test-Path $PidFile) {
        $orchPid = [int](Get-Content $PidFile -Raw).Trim()
        Stop-Process -Id $orchPid -Force -ErrorAction SilentlyContinue
        Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
        Write-Host "已请求结束 PID=$orchPid"
    } else {
        Write-Host "没有 PID 文件"
    }
    return
}

if (Test-Path $PidFile) {
    $old = [int](Get-Content $PidFile -Raw).Trim()
    $alive = Get-Process -Id $old -ErrorAction SilentlyContinue
    if ($alive) {
        Write-Host "已有编排进程在跑 (PID=$old)。先 -Status 查看，或 -Stop 后再启。"
        return
    }
    Remove-Item $PidFile -Force
}

$argList = @("-3", "-u", "-m", "tools.rerun_v3", "run")
if ($Only) {
    $argList += @("--only", $Only)
}

# 用 cmd 包一层做 stdout 追加重定向；Start-Process 脱离当前终端。
$cmdline = "py " + ($argList -join " ") + " >> `"$LogFile`" 2>&1"
$proc = Start-Process -FilePath "cmd.exe" `
    -ArgumentList "/c", $cmdline `
    -WorkingDirectory $Root `
    -WindowStyle Hidden `
    -PassThru

Set-Content -Path $PidFile -Value $proc.Id -Encoding ASCII
Write-Host "已脱机启动编排进程 PID=$($proc.Id)"
Write-Host "日志: $LogFile"
Write-Host "进度: py -3 -u -m tools.rerun_v3 status"
Write-Host "结束: .\run_rerun_v3.ps1 -Stop"
Write-Host "说明: 关 Cursor / 断网不影响此进程；电脑休眠或重启后请再执行本脚本续跑。"
