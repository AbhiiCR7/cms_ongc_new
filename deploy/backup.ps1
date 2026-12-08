# Backs up the SmartDesk database and the uploaded files (Windows). Safe while the app runs.
#   powershell -ExecutionPolicy Bypass -File deploy\backup.ps1
#   -> backups\<date-time>\database.dump, uploads.zip, SHA256SUMS.txt
# Copy the folder to ANOTHER machine or drive: a backup on the same disk is not enough.
param(
    [string]$EnvFile = ".env",
    [string]$Out = "backups"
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
$db = $config["POSTGRES_DB"]
$uploads = if ($config["UPLOAD_DIR"]) { $config["UPLOAD_DIR"] } else { "uploads" }
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$dir = Join-Path $Out $stamp
New-Item -ItemType Directory -Force $dir | Out-Null

# The dump is written inside the container and copied out: PowerShell would damage
# binary data sent through a pipe. -Fc is compressed and can be restored table by table.
$inside = "/tmp/smartdesk-$stamp.dump"
docker compose exec -T db pg_dump -Fc -U $user -d $db -f $inside
if ($LASTEXITCODE -ne 0) { throw "pg_dump failed" }
docker compose cp "db:$inside" (Join-Path $dir "database.dump")
if ($LASTEXITCODE -ne 0) { throw "copying the dump out of the container failed" }
docker compose exec -T db rm -f $inside | Out-Null

$zip = Join-Path $dir "uploads.zip"
if ((Test-Path $uploads) -and (Get-ChildItem $uploads -File | Select-Object -First 1)) {
    Compress-Archive -Path (Join-Path $uploads "*") -DestinationPath $zip
} else {
    # No uploads yet: an empty archive, so a restore always finds one.
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $full = Join-Path (Resolve-Path $dir).Path "uploads.zip"
    [IO.Compression.ZipFile]::Open($full, "Create").Dispose()
}

$files = Get-ChildItem $dir -File | Where-Object Name -ne "SHA256SUMS.txt"
$files | ForEach-Object {
    "{0}  {1}" -f (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower(), $_.Name
} | Set-Content -Encoding ascii (Join-Path $dir "SHA256SUMS.txt")

$count = (Get-ChildItem $uploads -File -ErrorAction SilentlyContinue | Measure-Object).Count
Write-Output "Backup written to $dir ($count uploaded files)"
Get-ChildItem $dir | Format-Table Name, Length -AutoSize
