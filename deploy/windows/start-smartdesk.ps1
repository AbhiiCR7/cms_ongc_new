# Starts SmartDesk on the office PC: database, database updates, then the website and API
# on one HTTPS address. install.ps1 makes Windows run this at sign-in; you can also run it:
#   powershell -ExecutionPolicy Bypass -File deploy\windows\start-smartdesk.ps1
# Stop it with deploy\windows\stop-smartdesk.ps1 (or Ctrl+C in this window).
# Logs: logs\smartdesk-<date_time>.log and .err.log (uvicorn writes its messages to .err.log)
param(
    [int]$Port = 443,
    [int]$Workers = 2,
    [switch]$Http  # plain HTTP, only for a quick test on this PC
)
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "common.ps1")
Set-Location $Root

$config = Read-EnvFile (Join-Path $Root ".env")
if (-not $config["POSTGRES_PASSWORD"]) { throw ".env is missing. Run deploy\windows\install.ps1 first." }
if (-not (Test-Path $Python)) { throw "backend\.venv is missing. Run deploy\windows\install.ps1 first." }
if (-not ($config["WEB_DIST"] -or $env:WEB_DIST)) { Write-Warn "WEB_DIST is not set in .env: only the API will answer." }

Write-Step "Waiting for Docker and the database"
Wait-Docker
Invoke-Checked "Starting the database" { docker compose up -d db }
Wait-Database $config
Write-Ok "Database ready"

Write-Step "Database updates (Alembic)"
Push-Location (Join-Path $Root "backend")
try { Invoke-Checked "alembic upgrade" { & $Python -m alembic upgrade head } } finally { Pop-Location }

if ($config["AI_ENABLED"] -ne "false") {
    try {
        Invoke-RestMethod -TimeoutSec 5 ($config["OLLAMA_URL"] + "/api/tags") | Out-Null
        Write-Ok "Ollama answers"
    } catch {
        Write-Warn "Ollama does not answer: SmartDesk works, but AI drafts and chat wait until it runs."
    }
}

$arguments = @("-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", $Port,
    "--workers", $Workers, "--no-server-header", "--log-level", "info")
if (-not $Http) {
    $crt = Join-Path $CertDir "smartdesk.crt"
    $key = Join-Path $CertDir "smartdesk.key"
    if (-not (Test-Path $crt)) { throw "No certificate in deploy\certs. Run deploy\windows\make-cert.ps1." }
    # Quotes: Start-Process does not add them, and install folders may contain spaces.
    $arguments += @("--ssl-certfile", "`"$crt`"", "--ssl-keyfile", "`"$key`"")
}
$logs = Join-Path $Root "logs"
New-Item -ItemType Directory -Force $logs | Out-Null
$stamp = Get-Date -Format "yyyy-MM-dd_HHmmss"
$scheme = if ($Http) { "http" } else { "https" }

Write-Step "SmartDesk on ${scheme}://$($env:COMPUTERNAME.ToLower()):$Port ($Workers worker processes)"
Write-Host "   Logs: $logs"
$server = Start-Process -FilePath $Python -ArgumentList $arguments -WorkingDirectory (Join-Path $Root "backend") `
    -NoNewWindow -PassThru `
    -RedirectStandardOutput (Join-Path $logs "smartdesk-$stamp.log") `
    -RedirectStandardError (Join-Path $logs "smartdesk-$stamp.err.log")
try {
    $server.WaitForExit()
} finally {
    # /T: the worker processes too. Stopping only the main process leaves them running.
    if (-not $server.HasExited) { taskkill /PID $server.Id /T /F | Out-Null }
}
exit $server.ExitCode
