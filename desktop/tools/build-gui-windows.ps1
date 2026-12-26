param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$OutputDirectory
)
$ErrorActionPreference = 'Stop'
if ((go env GOHOSTOS) -ne 'windows') { throw 'Run this script on a Windows build host' }
$null = Get-Command gcc -ErrorAction Stop
$desktopRoot = Split-Path -Parent $PSScriptRoot
$repoRoot = Split-Path -Parent $desktopRoot
$guiRoot = Join-Path $desktopRoot 'gui'
$OutputDirectory = [System.IO.Path]::GetFullPath($OutputDirectory)
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
Copy-Item -LiteralPath (Join-Path $repoRoot 'android/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png') -Destination (Join-Path $guiRoot 'assets/ic_launcher.png') -Force
$oldCGO = $env:CGO_ENABLED
$oldGOOS = $env:GOOS
$oldGOARCH = $env:GOARCH
Push-Location $guiRoot
try {
    $env:CGO_ENABLED = '1'
    $env:GOOS = 'windows'
    $env:GOARCH = (go env GOHOSTARCH)
    go mod tidy
    if ($LASTEXITCODE -ne 0) { throw 'go mod tidy failed' }
    go build -mod=readonly -trimpath '-ldflags=-H=windowsgui' -o (Join-Path $OutputDirectory 'mbox-gui.exe') .
    if ($LASTEXITCODE -ne 0) { throw 'go build failed' }
} finally {
    $env:CGO_ENABLED = $oldCGO
    $env:GOOS = $oldGOOS
    $env:GOARCH = $oldGOARCH
    Pop-Location
}
Write-Host "Built MBox GUI (Windows preview): $(Join-Path $OutputDirectory 'mbox-gui.exe')"
