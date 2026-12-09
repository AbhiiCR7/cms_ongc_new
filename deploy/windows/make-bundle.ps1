# Makes the OFFLINE install bundle, on a PC WITH internet (this development laptop).
#   powershell -ExecutionPolicy Bypass -File deploy\windows\make-bundle.ps1 [-Version 1.0.0] [-WithModels]
# Result: bundle\smartdesk-<version>\  Copy that folder to the office PC (USB disk or an
# internal share) and run deploy\windows\install.ps1 there. Nothing else is downloaded there.
#
# What it holds:
#   the source code of the last commit (git archive; uncommitted changes are NOT included)
#   frontend\dist   the built website
#   wheels\         every Python package for Windows + Python 3.13 (downloaded from PyPI here)
#   images\         the database image (docker save)
#   models\         with -WithModels: the two Ollama models (about 5 GB)
#   installers\     EMPTY: put the Python, Docker Desktop, Ollama and Tesseract installers here
#   SHA256SUMS.txt  install.ps1 checks every file against it
param(
    [string]$Version = "1.0.0",
    [switch]$WithModels
)
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "common.ps1")
Set-Location $Root

$out = Join-Path $Root "bundle\smartdesk-$Version"
if (Test-Path $out) { throw "$out already exists. Delete it or use another -Version." }
$dirty = Get-NativeOutput { git status --porcelain --untracked-files=no }
if ($dirty) { Write-Warn "You have uncommitted changes: they are NOT in the bundle (it uses the last commit)." }
$commit = (Get-NativeOutput { git rev-parse --short HEAD }).Trim()

Write-Step "1. Source code of commit $commit"
New-Item -ItemType Directory -Force $out | Out-Null
$zip = Join-Path $env:TEMP "smartdesk-$Version-src.zip"
Invoke-Checked "git archive" { git archive --format=zip -o $zip HEAD }
Expand-Archive -Path $zip -DestinationPath $out
Remove-Item $zip

Write-Step "2. Website build (npm run build)"
Push-Location (Join-Path $Root "frontend")
try { Invoke-Checked "npm run build" { npm run build } } finally { Pop-Location }
Copy-Item -Recurse (Join-Path $Root "frontend\dist") (Join-Path $out "frontend\dist")

Write-Step "3. Python packages for Windows, Python 3.13"
$pip = $null
foreach ($candidate in @("py -3.13", "py", "python")) {
    $parts = $candidate.Split(" ")
    if (-not (Get-Command $parts[0] -ErrorAction SilentlyContinue)) { continue }
    $rest = @($parts | Select-Object -Skip 1)
    if ((Test-Native { & $parts[0] @rest -m pip --version }) -eq 0) { $pip = $parts; break }
}
if (-not $pip) { throw "No Python with pip found (needed only here, to download the packages)." }
$pipArgs = @($pip | Select-Object -Skip 1) + @("-m", "pip", "download", "--dest", (Join-Path $out "wheels"),
    "-r", (Join-Path $Root "backend\requirements.lock.txt"), "--only-binary=:all:",
    "--platform", "win_amd64", "--python-version", "3.13", "--implementation", "cp",
    "--disable-pip-version-check", "--quiet")
Invoke-Checked "pip download" { & $pip[0] @pipArgs }
# pip is needed to install the others on the office PC; the new venv already has one.
Write-Ok ("{0} packages" -f (Get-ChildItem (Join-Path $out "wheels") -File).Count)

Write-Step "4. Database image"
if ((Test-Native { docker image inspect pgvector/pgvector:pg16 }) -ne 0) {
    throw "pgvector/pgvector:pg16 is not on this PC. Run: docker pull pgvector/pgvector:pg16"
}
New-Item -ItemType Directory -Force (Join-Path $out "images") | Out-Null
Invoke-Checked "docker save" { docker save -o (Join-Path $out "images\pgvector-pg16.tar") pgvector/pgvector:pg16 }
Write-Ok "images\pgvector-pg16.tar"

if ($WithModels) {
    Write-Step "5. AI models (only the two SmartDesk uses)"
    $config = Read-EnvFile (Join-Path $Root ".env")
    $source = if ($env:OLLAMA_MODELS) { $env:OLLAMA_MODELS } else { Join-Path $env:USERPROFILE ".ollama\models" }
    foreach ($model in @($config["LLM_MODEL"], $config["EMBED_MODEL"])) {
        if (-not $model) { continue }
        $name, $tag = $model.Split(":")
        if (-not $tag) { $tag = "latest" }
        $manifest = "manifests\registry.ollama.ai\library\$name\$tag"
        $from = Join-Path $source $manifest
        if (-not (Test-Path $from)) { throw "Model $model not found in $source (ollama pull $model)" }
        $to = Join-Path $out "models\$manifest"
        New-Item -ItemType Directory -Force (Split-Path $to) | Out-Null
        Copy-Item $from $to
        $layers = Get-Content $from -Raw | ConvertFrom-Json
        $digests = @($layers.config.digest) + @($layers.layers | ForEach-Object { $_.digest })
        New-Item -ItemType Directory -Force (Join-Path $out "models\blobs") | Out-Null
        foreach ($digest in $digests) {
            $blob = $digest.Replace(":", "-")
            Copy-Item (Join-Path $source "blobs\$blob") (Join-Path $out "models\blobs\$blob")
        }
        Write-Ok "Model $model"
    }
}

Write-Step "6. Installers folder, version note and checksums"
$installers = Join-Path $out "installers"
New-Item -ItemType Directory -Force $installers | Out-Null
@"
Put these installers here before copying the bundle (download them on a PC with internet,
from the official sites only; docs\INSTALL_WINDOWS.md step 1):
  python-3.13.x-amd64.exe              python.org
  Docker Desktop Installer.exe         docker.com
  OllamaSetup.exe                      ollama.com     (skip if the PC has no AI)
  tesseract-ocr-w64-setup-5.x.exe      github.com/UB-Mannheim/tesseract
Not checked by SHA256SUMS.txt: check each one's signature (right-click > Properties >
Digital Signatures) before running it.
"@ | Set-Content -Encoding ascii (Join-Path $installers "README.txt")

@"
SmartDesk $Version
Commit:   $commit
Made:     $(Get-Date -Format "yyyy-MM-dd HH:mm")
Python packages for Windows x64, Python 3.13. Database image pgvector/pgvector:pg16.
Models included: $(if ($WithModels) { "yes" } else { "no (copy %USERPROFILE%\.ollama\models by hand)" })
"@ | Set-Content -Encoding ascii (Join-Path $out "VERSION.txt")

$sums = Join-Path $out "SHA256SUMS.txt"
$lines = Get-ChildItem -Recurse -File $out |
    Where-Object { $_.FullName -ne $sums -and $_.FullName -notlike "$installers\*" } |
    ForEach-Object {
        $relative = $_.FullName.Substring($out.Length + 1)
        "{0}  {1}" -f (Get-FileHash -Algorithm SHA256 $_.FullName).Hash.ToLower(), $relative
    }
[IO.File]::WriteAllLines($sums, [string[]]$lines, (New-Object Text.UTF8Encoding $false))

$size = (Get-ChildItem -Recurse -File $out | Measure-Object Length -Sum).Sum / 1MB
Write-Step ("Bundle ready: {0} ({1:N0} MB, {2} files checked)" -f $out, $size, $lines.Count)
