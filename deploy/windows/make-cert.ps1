# Makes a TEST certificate so the pilot runs on HTTPS before IT gives a real one.
#   powershell -ExecutionPolicy Bypass -File deploy\windows\make-cert.ps1 [-HostName smartdesk-pc] [-IpAddress 10.0.0.5]
# Writes deploy\certs\smartdesk.crt and smartdesk.key (never in Git). Browsers warn about a
# test certificate until IT's own certificate is put in the same two files.
# Needs openssl: Git for Windows has one (C:\Program Files\Git\usr\bin\openssl.exe).
param(
    [string]$HostName = $env:COMPUTERNAME.ToLower(),
    [string]$IpAddress = "",
    [int]$Days = 825,
    [switch]$Force
)
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "common.ps1")

$crt = Join-Path $CertDir "smartdesk.crt"
$key = Join-Path $CertDir "smartdesk.key"
if ((Test-Path $crt) -and -not $Force) {
    Write-Ok "A certificate is already there ($crt). Use -Force to replace it."
    return
}
$openssl = Find-OpenSsl
if (-not $openssl) { throw "openssl not found. Install Git for Windows, or ask IT for a certificate." }

if (-not $IpAddress) {
    $IpAddress = (Get-NetIPAddress -AddressFamily IPv4 |
        Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" -and $_.PrefixOrigin -ne "WellKnown" } |
        Select-Object -First 1).IPAddress
}
$names = @("DNS:$HostName", "DNS:localhost", "IP:127.0.0.1")
if ($IpAddress) { $names += "IP:$IpAddress" }
New-Item -ItemType Directory -Force $CertDir | Out-Null

& $openssl req -x509 -newkey rsa:2048 -sha256 -nodes -days $Days `
    -keyout $key -out $crt -subj "/CN=$HostName/O=SmartDesk test certificate" `
    -addext ("subjectAltName=" + ($names -join ","))
if ($LASTEXITCODE -ne 0) { throw "openssl failed" }

# Only this Windows user and the administrators may read the private key.
icacls $key /inheritance:r /grant:r "${env:USERNAME}:F" "*S-1-5-32-544:F" | Out-Null
Write-Ok "Test certificate for $($names -join ', ') written to $CertDir (valid $Days days)"
