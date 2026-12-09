# Helpers shared by the Windows scripts in this folder. Not run on its own.
# Windows PowerShell 5.1 (built into Windows 10 and 11); no extra modules needed.

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$Python = Join-Path $Root "backend\.venv\Scripts\python.exe"
$CertDir = Join-Path $Root "deploy\certs"

function Write-Step([string]$text) { Write-Host "`n== $text" -ForegroundColor Cyan }
function Write-Ok([string]$text) { Write-Host "   OK  $text" -ForegroundColor Green }
function Write-Warn([string]$text) { Write-Host "   !!  $text" -ForegroundColor Yellow }

function Read-EnvFile([string]$path) {
    $values = @{}
    if (Test-Path $path) {
        foreach ($line in Get-Content $path) {
            if ($line -match '^\s*([A-Z_0-9]+)\s*=\s*(.*)$') { $values[$Matches[1]] = $Matches[2].Trim() }
        }
    }
    return $values
}

function Test-Admin {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    return (New-Object Security.Principal.WindowsPrincipal $identity).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Find-OpenSsl {
    $found = Get-Command openssl -ErrorAction SilentlyContinue
    if ($found) { return $found.Source }
    foreach ($path in @("$env:ProgramFiles\Git\usr\bin\openssl.exe", "$env:ProgramFiles\OpenSSL-Win64\bin\openssl.exe")) {
        if (Test-Path $path) { return $path }
    }
    return $null
}

# Docker Desktop takes a minute or two to start after sign-in.
function Wait-Docker([int]$seconds = 300) {
    $ErrorActionPreference = "Continue"  # docker writes to stderr while it starts
    $until = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $until) {
        docker info *> $null
        if ($LASTEXITCODE -eq 0) { return }
        Start-Sleep -Seconds 5
    }
    throw "Docker is not running after $seconds seconds. Start Docker Desktop and try again."
}

function Wait-Database([hashtable]$config, [int]$seconds = 120) {
    $ErrorActionPreference = "Continue"
    $until = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $until) {
        docker compose exec -T db pg_isready -U $config["POSTGRES_USER"] -d $config["POSTGRES_DB"] *> $null
        if ($LASTEXITCODE -eq 0) { return }
        Start-Sleep -Seconds 2
    }
    throw "The database did not become ready in $seconds seconds (docker compose logs db)."
}

function Invoke-Checked([string]$what, [scriptblock]$block) {
    & $block
    if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)" }
}

# Runs a program and returns its exit code, hiding its output. (In Windows PowerShell 5.1,
# redirecting a program's error output with "Stop" in force would end the script.)
function Test-Native([scriptblock]$block) {
    $ErrorActionPreference = "Continue"
    & $block *> $null
    return $LASTEXITCODE
}

# Runs a program and returns its normal output as text ("" on failure).
function Get-NativeOutput([scriptblock]$block) {
    $ErrorActionPreference = "Continue"
    $text = (& $block 2> $null) -join "`n"
    if ($LASTEXITCODE -ne 0) { return "" }
    return $text
}

function Find-Python313 {
    $probe = "import sys; print(sys.executable if sys.version_info[:2] == (3, 13) else '')"
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $exe = Get-NativeOutput { py -3.13 -c $probe }
        if ($exe) { return $exe.Trim() }
    }
    if (Get-Command python -ErrorAction SilentlyContinue) {
        $exe = Get-NativeOutput { python -c $probe }
        if ($exe) { return $exe.Trim() }
    }
    return $null
}
