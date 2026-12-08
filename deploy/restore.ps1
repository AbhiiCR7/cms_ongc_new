# Restores a SmartDesk backup made by deploy\backup.ps1 (Windows).
#
# Practice restore (safe, the live data is not touched):
#   powershell -ExecutionPolicy Bypass -File deploy\restore.ps1 -From backups\<date> `
#       -Database smartdesk_restore -UploadsTo restore-check\uploads
#
# Real restore after a disaster: stop the backend first, then
#   powershell -ExecutionPolicy Bypass -File deploy\restore.ps1 -From backups\<date> -Force
# -Force replaces the live database and upload folder named in .env.
param(
    [Parameter(Mandatory = $true)][string]$From,
    [string]$EnvFile = ".env",
    [string]$Database = "",
    [string]$UploadsTo = "",
    [switch]$Force
)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

function Read-EnvFile([string]$path) {
    $values = @{}
    foreach ($line in Get-Content $path) {
        if ($line -match '^\s*([A-Z_]+)\s*=\s*(.*)$') { $values[$Matches[1]] = $Matches[2].Trim() }
    }
    return $values
}

$config = Read-EnvFile $EnvFile
$user = $config["POSTGRES_USER"]
$liveDb = $config["POSTGRES_DB"]
$liveUploads = if ($config["UPLOAD_DIR"]) { $config["UPLOAD_DIR"] } else { "uploads" }
if (-not $Database) { $Database = $liveDb }
if (-not $UploadsTo) { $UploadsTo = $liveUploads }
if ($Database -notmatch '^[a-z_][a-z0-9_]*$') { throw "Database name may use a-z, 0-9 and _ only." }

# 1. The files must be exactly what the backup wrote.
foreach ($line in Get-Content (Join-Path $From "SHA256SUMS.txt")) {
    $hash, $name = $line -split '\s+', 2
    $actual = (Get-FileHash (Join-Path $From $name) -Algorithm SHA256).Hash.ToLower()
    if ($actual -ne $hash) { throw "$name is damaged (checksum differs). Do not restore it." }
}
Write-Output "Checksums OK"

# 2. Never overwrite live data by accident.
$replacingLive = ($Database -eq $liveDb) -or
    ((Resolve-Path $UploadsTo -ErrorAction SilentlyContinue).Path -eq
     (Resolve-Path $liveUploads -ErrorAction SilentlyContinue).Path)
if ($replacingLive -and -not $Force) {
    throw "This would replace the LIVE data. Stop the backend and add -Force, or restore to another -Database and -UploadsTo."
}
if ((Test-Path $UploadsTo) -and (Get-ChildItem $UploadsTo -File | Select-Object -First 1) -and -not $Force) {
    throw "$UploadsTo is not empty. Choose an empty folder or add -Force."
}

# 3. Database: recreate it and load the dump.
$inside = "/tmp/smartdesk-restore.dump"
docker compose cp (Join-Path $From "database.dump") "db:$inside"
if ($LASTEXITCODE -ne 0) { throw "copying the dump into the container failed" }
docker compose exec -T db psql -v ON_ERROR_STOP=1 -U $user -d postgres `
    -c "DROP DATABASE IF EXISTS $Database WITH (FORCE)" -c "CREATE DATABASE $Database OWNER $user"
if ($LASTEXITCODE -ne 0) { throw "could not recreate database $Database" }
docker compose exec -T db pg_restore --exit-on-error --no-owner -U $user -d $Database $inside
if ($LASTEXITCODE -ne 0) { throw "pg_restore failed" }
docker compose exec -T db rm -f $inside | Out-Null

# 4. Uploaded files.
if ($Force -and (Test-Path $UploadsTo)) { Remove-Item -Recurse -Force $UploadsTo }
New-Item -ItemType Directory -Force $UploadsTo | Out-Null
Expand-Archive -Path (Join-Path $From "uploads.zip") -DestinationPath $UploadsTo -Force

$complaints = docker compose exec -T db psql -U $user -d $Database -tAc "SELECT count(*) FROM complaints"
$files = (Get-ChildItem $UploadsTo -File | Measure-Object).Count
Write-Output "Restored into database '$Database' ($($complaints.Trim()) complaints) and '$UploadsTo' ($files files)."
