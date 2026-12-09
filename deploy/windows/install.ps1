# Installs SmartDesk on the office Windows PC WITHOUT internet, from the bundle folder made
# by make-bundle.ps1. Copy the whole bundle folder to the PC (e.g. C:\SmartDesk), then in
# PowerShell, as the Windows user who will run SmartDesk:
#   cd C:\SmartDesk
#   powershell -ExecutionPolicy Bypass -File deploy\windows\install.ps1
# Run it again at any time: every step skips what is already done.
# Before: install Python 3.13, Docker Desktop, Ollama and Tesseract from the installers\
# folder (docs\INSTALL_WINDOWS.md, step 1). Firewall and Task Scheduler steps need
# "Run as administrator"; without it they are skipped and the commands are printed.
param(
    [int]$Port = 443,
    [string]$HostName = $env:COMPUTERNAME.ToLower(),
    [switch]$DemoUsers,  # fake test users (spicuser, hwadmin, ...) for training, never with real staff
    [switch]$NoTask,
    [switch]$NoFirewall
)
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "common.ps1")
Set-Location $Root
$problems = @()

Write-Step "1. Checking the bundle"
$sums = Join-Path $Root "SHA256SUMS.txt"
if (Test-Path $sums) {
    $bad = 0
    foreach ($line in Get-Content $sums) {
        if ($line -notmatch '^([0-9a-f]{64})\s+\*?(.+)$') { continue }
        $file = Join-Path $Root $Matches[2]
        if (-not (Test-Path $file) -or (Get-FileHash -Algorithm SHA256 $file).Hash.ToLower() -ne $Matches[1]) {
            Write-Warn "Damaged or missing: $($Matches[2])"; $bad++
        }
    }
    if ($bad) { throw "$bad bundle files are damaged. Copy the bundle again." }
    Write-Ok "All bundle files match SHA256SUMS.txt"
} else {
    Write-Warn "No SHA256SUMS.txt (not a bundle?): skipping the check"
}

Write-Step "2. Checking the programs SmartDesk needs"
$py = Find-Python313
if ($py) { Write-Ok "Python 3.13 ($py)" } else { $problems += "Python 3.13 (installers\python-3.13*.exe, tick 'Add python.exe to PATH')" }
if (Get-Command docker -ErrorAction SilentlyContinue) { Write-Ok "Docker" } else { $problems += "Docker Desktop (installers\Docker Desktop Installer.exe)" }
$ollama = Get-Command ollama -ErrorAction SilentlyContinue
if ($ollama) { Write-Ok "Ollama" } else { Write-Warn "Ollama missing: SmartDesk works, but without AI (installers\OllamaSetup.exe)" }
$tesseract = "$env:ProgramFiles\Tesseract-OCR\tesseract.exe"
if (Test-Path $tesseract) { Write-Ok "Tesseract" } else { Write-Warn "Tesseract missing: text in photos is not read (installers\tesseract-ocr-w64-setup-*.exe)" }
if ($problems) {
    $problems | ForEach-Object { Write-Host "   MISSING  $_" -ForegroundColor Red }
    throw "Install the missing programs, open a new PowerShell window and run install.ps1 again."
}

Write-Step "3. Settings file (.env)"
$envFile = Join-Path $Root ".env"
if (Test-Path $envFile) {
    Write-Ok ".env already exists: kept as it is"
} else {
    $bytes = New-Object byte[] 24
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $dbPassword = ($bytes | ForEach-Object { $_.ToString("x2") }) -join ""
    $lines = Get-Content (Join-Path $Root ".env.example")
    $set = @{
        "POSTGRES_PASSWORD" = $dbPassword
        "COOKIE_SECURE" = "true"
        "ENABLE_API_DOCS" = "false"
        "MALWARE_SCAN" = "defender"
        "TESSERACT_CMD" = $tesseract
        "WEB_DIST" = "frontend/dist"
        "UPLOAD_DIR" = "./uploads"
    }
    $out = foreach ($line in $lines) {
        if ($line -match '^\s*([A-Z_0-9]+)\s*=' -and $set.ContainsKey($Matches[1])) {
            "$($Matches[1])=$($set[$Matches[1]])"; $set.Remove($Matches[1])
        } else { $line }
    }
    $out += $set.GetEnumerator() | ForEach-Object { "$($_.Key)=$($_.Value)" }
    # UTF-8 without BOM, so Python reads the first line correctly.
    [IO.File]::WriteAllLines($envFile, [string[]]$out, (New-Object Text.UTF8Encoding $false))
    icacls $envFile /inheritance:r /grant:r "${env:USERNAME}:F" "*S-1-5-32-544:F" | Out-Null
    Write-Ok ".env written with a new random database password (only you and admins can read it)"
}
$config = Read-EnvFile $envFile

Write-Step "4. Database image"
Wait-Docker
if ((Test-Native { docker image inspect pgvector/pgvector:pg16 }) -eq 0) {
    Write-Ok "pgvector/pgvector:pg16 already loaded"
} else {
    $image = Join-Path $Root "images\pgvector-pg16.tar"
    if (-not (Test-Path $image)) { throw "images\pgvector-pg16.tar is missing from the bundle" }
    Invoke-Checked "docker load" { docker load -i $image }
    Write-Ok "Loaded pgvector/pgvector:pg16"
}

Write-Step "5. Python packages (from the wheels folder, no internet)"
if (-not (Test-Path $Python)) {
    Invoke-Checked "Creating backend\.venv" { & $py -m venv (Join-Path $Root "backend\.venv") }
}
Invoke-Checked "pip install" {
    & $Python -m pip install --no-index --find-links (Join-Path $Root "wheels") `
        -r (Join-Path $Root "backend\requirements.lock.txt") --quiet --disable-pip-version-check
}
Write-Ok "Packages installed"

Write-Step "6. AI models"
if ($ollama) {
    $models = Join-Path $Root "models"
    $target = if ($env:OLLAMA_MODELS) { $env:OLLAMA_MODELS } else { Join-Path $env:USERPROFILE ".ollama\models" }
    if (Test-Path (Join-Path $models "manifests")) {
        New-Item -ItemType Directory -Force $target | Out-Null
        robocopy $models $target /E /XC /XN /XO /NFL /NDL /NJH /NJS /NP | Out-Null
        if ($LASTEXITCODE -ge 8) { throw "Copying the AI models failed (robocopy $LASTEXITCODE)" }
        $global:LASTEXITCODE = 0
        Write-Ok "Models copied to $target"
    }
    $list = Get-NativeOutput { ollama list }
    foreach ($name in @($config["LLM_MODEL"], $config["EMBED_MODEL"])) {
        if ($list -match [regex]::Escape($name)) { Write-Ok "Model $name" }
        else { Write-Warn "Model $name not found (is Ollama running? restart it after copying models)" }
    }
}

Write-Step "7. Database and its tables"
Invoke-Checked "Starting the database" { docker compose up -d db }
Wait-Database $config
Push-Location (Join-Path $Root "backend")
try {
    Invoke-Checked "alembic upgrade" { & $Python -m alembic upgrade head }
    if ($DemoUsers) {
        if (-not $config["SEED_PASSWORD"]) { Write-Warn "Set SEED_PASSWORD in .env first (10+ characters)" }
        else { Invoke-Checked "Demo users" { & $Python -m scripts.seed } }
    }
} finally { Pop-Location }
Write-Ok "Database up to date"

Write-Step "8. HTTPS certificate"
& (Join-Path $PSScriptRoot "make-cert.ps1") -HostName $HostName

Write-Step "9. Firewall and start at sign-in"
$start = Join-Path $PSScriptRoot "start-smartdesk.ps1"
$firewall = "netsh advfirewall firewall add rule name=`"SmartDesk HTTPS`" dir=in action=allow protocol=TCP localport=$Port profile=domain,private"
$admin = Test-Admin
if ($NoFirewall) {
    Write-Ok "Firewall skipped (-NoFirewall)"
} elseif (-not $admin) {
    Write-Warn "Not administrator. To let other PCs in, run as administrator:`n       $firewall"
} else {
    if ((Test-Native { netsh advfirewall firewall show rule name="SmartDesk HTTPS" }) -ne 0) {
        Invoke-Checked "Firewall rule" { Invoke-Expression $firewall | Out-Null }
    }
    $global:LASTEXITCODE = 0
    Write-Ok "Firewall lets in TCP $Port from the office network (domain and private, not public)"
}
if ($NoTask) {
    Write-Ok "Start at sign-in skipped (-NoTask)"
} else {
    $action = New-ScheduledTaskAction -Execute "powershell.exe" -WorkingDirectory $Root `
        -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$start`" -Port $Port"
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
    $settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 `
        -RestartInterval (New-TimeSpan -Minutes 2) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    try {
        Register-ScheduledTask -TaskName "SmartDesk" -Action $action -Trigger $trigger -Settings $settings `
            -Description "Starts SmartDesk (database, website, API) at sign-in" -Force | Out-Null
        Write-Ok "Task 'SmartDesk' starts it at sign-in. Docker Desktop: Settings > General > 'Start when you sign in'"
    } catch {
        Write-Warn "Could not register the task ($($_.Exception.Message)). Start it by hand: $start"
    }
}

Write-Step "Done"
Write-Host "   Start now:          powershell -ExecutionPolicy Bypass -File deploy\windows\start-smartdesk.ps1"
Write-Host "   Open:               https://${HostName}:$Port  (test certificate: the browser warns once)"
Write-Host "   First super admin:  cd backend; .venv\Scripts\python -m scripts.create_admin"
Write-Host "   Backups:            powershell -ExecutionPolicy Bypass -File deploy\backup.ps1"
