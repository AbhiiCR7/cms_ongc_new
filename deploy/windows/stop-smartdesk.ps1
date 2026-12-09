# Stops SmartDesk (the website and API) on this PC. The database keeps running in Docker.
#   powershell -ExecutionPolicy Bypass -File deploy\windows\stop-smartdesk.ps1
# Use this, not only "End" in Task Scheduler: that ends the start script but can leave the
# server's worker processes running.
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "common.ps1")

try { Stop-ScheduledTask -TaskName "SmartDesk" -ErrorAction Stop } catch { }

# start-smartdesk.ps1 always passes --no-server-header; the development server does not.
$servers = @(Get-CimInstance Win32_Process -Filter "Name like 'python%'" |
    Where-Object { $_.CommandLine -like "*uvicorn app.main:app*--no-server-header*" })
$ids = @($servers | ForEach-Object { $_.ProcessId })
# Worker processes whose main process is already gone.
$orphans = @(Get-CimInstance Win32_Process -Filter "Name like 'python%'" |
    Where-Object { $_.CommandLine -like "*multiprocessing.spawn*" -and $_.ParentProcessId -notin $ids -and
        -not (Get-Process -Id $_.ParentProcessId -ErrorAction SilentlyContinue) })

if (-not $servers -and -not $orphans) { Write-Ok "SmartDesk is not running"; return }
# Only the top process of each tree (on Windows a venv python.exe starts the real one as a child).
$tops = @($servers | Where-Object { $_.ParentProcessId -notin $ids } | ForEach-Object { $_.ProcessId })
foreach ($id in $tops) { Test-Native { taskkill /PID $id /T /F } | Out-Null }
foreach ($p in $orphans) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
Write-Ok ("Stopped {0} server(s) and {1} leftover worker processes" -f $tops.Count, $orphans.Count)
