[CmdletBinding()]
param(
    [Alias("y")]
    [switch]$Yes,
    [Alias("h")]
    [switch]$Help
)

$ErrorActionPreference = "Stop"

$Repo = "vinifreittas/MuPlayer"
$RepoUrl = "https://github.com/$Repo.git"
$ReleaseBaseUrl = "https://github.com/$Repo/releases/latest/download"

if ($Help) {
    @"
MuPlayer Plug-and-Play Installer (Windows)

Usage:
  irm https://vinifreittas.github.io/MuPlayer/install.ps1 | iex
  & ([scriptblock]::Create((irm https://vinifreittas.github.io/MuPlayer/install.ps1))) -Yes

Options:
  -Yes, -y    Skip confirmation prompt and install automatically
  -Help, -h   Show this help message
"@
    exit 0
}

function Write-Info($msg)    { Write-Host $msg -ForegroundColor Cyan }
function Write-Success($msg) { Write-Host "✓ $msg" -ForegroundColor Green }
function Write-Warn($msg)    { Write-Host "! $msg" -ForegroundColor Yellow }
function Write-Fail($msg)    { Write-Host "✗ $msg" -ForegroundColor Red; exit 1 }

# 1. Detect Architecture
$Arch = $env:PROCESSOR_ARCHITECTURE
if ($Arch -ne "AMD64") {
    Write-Fail "Unsupported Windows architecture: $Arch (only x86_64/AMD64 precompiled assets are currently published)."
}

$DataDir = Join-Path $env:LOCALAPPDATA "vinifreittas\MuPlayer"
$BinDir  = Join-Path $DataDir "bin"
$LibsDir = Join-Path $DataDir "libs"
$LibMpvName  = "libmpv-2.dll"
$LibMpvAsset = "libmpv-windows-x86_64.dll"
$QjsAsset    = "qjs-windows-x86_64.exe"

function Install-Asset($AssetName, $DestPath) {
    $TempFile = [System.IO.Path]::GetTempFileName()
    try {
        Invoke-WebRequest -Uri "$ReleaseBaseUrl/$AssetName" -OutFile $TempFile -UseBasicParsing
        if ((Get-Item $TempFile).Length -le 0) {
            Write-Fail "Downloaded empty asset for $AssetName."
        }
        Move-Item -Force -Path $TempFile -Destination $DestPath
    } finally {
        if (Test-Path $TempFile) { Remove-Item -Force $TempFile -ErrorAction SilentlyContinue }
    }
}

# 2. Detect existing dependencies (repo-managed only)
$UvLocalBin = Join-Path $env:USERPROFILE ".local\bin\uv.exe"
$UvCargoBin = Join-Path $env:USERPROFILE ".cargo\bin\uv.exe"
$HasUv = [bool](Get-Command uv -ErrorAction SilentlyContinue) -or (Test-Path $UvLocalBin) -or (Test-Path $UvCargoBin)

$HasAudio = Test-Path (Join-Path $LibsDir $LibMpvName)
$HasJs    = Test-Path (Join-Path $BinDir "qjs.exe")

# 3. Display installation plan
Write-Host ""
Write-Host "=== MuPlayer Installer ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "  System:   Windows ($Arch)"
Write-Host "  Data dir: $DataDir"
Write-Host ""

if ($HasUv) {
    Write-Success "uv package manager: already installed"
} else {
    Write-Warn "uv package manager: missing (will install)"
}

if ($HasAudio) {
    Write-Success "Official libmpv: already installed in $LibsDir"
} else {
    Write-Warn "Official libmpv: missing (will download $LibMpvAsset to $LibsDir)"
}

if ($HasJs) {
    Write-Success "Official qjs: already installed in $BinDir"
} else {
    Write-Warn "Official qjs: missing (will download $QjsAsset to $BinDir)"
}

Write-Host "  MuPlayer CLI/TUI will be installed/updated via 'uv tool install'." -ForegroundColor DarkGray
Write-Host ""

# 4. Single confirmation prompt
if (-not $Yes -and $env:MUPLAYER_YES -ne "1") {
    $Reply = Read-Host "Proceed with installation? [Y/n]"
    if ($Reply -and $Reply -notmatch "^[Yy](es)?$") {
        Write-Host "Installation cancelled."
        exit 0
    }
}

# 5. Install uv if missing
if (-not $HasUv) {
    Write-Info "`nInstalling uv..."
    Invoke-Expression (Invoke-RestMethod -Uri "https://astral.sh/uv/install.ps1")
}

$env:PATH = "$(Join-Path $env:USERPROFILE '.local\bin');$(Join-Path $env:USERPROFILE '.cargo\bin');$env:PATH"

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Fail "'uv' installation succeeded but 'uv' was not found in PATH."
}

# 6. Install / update MuPlayer via uv tool
Write-Info "`nInstalling MuPlayer via uv..."
& uv tool install --reinstall $RepoUrl
if ($LASTEXITCODE -ne 0) {
    Write-Fail "Failed to install MuPlayer via uv."
}

# 7. Download missing official assets (user-local)
if (-not $HasAudio -or -not $HasJs) {
    if (-not $HasAudio) {
        Write-Info "`nDownloading $LibMpvAsset..."
        New-Item -ItemType Directory -Force -Path $LibsDir | Out-Null
        Install-Asset $LibMpvAsset (Join-Path $LibsDir $LibMpvName)
        Write-Success "Installed $LibMpvName to $LibsDir"
    }

    if (-not $HasJs) {
        Write-Info "`nDownloading $QjsAsset..."
        New-Item -ItemType Directory -Force -Path $BinDir | Out-Null
        Install-Asset $QjsAsset (Join-Path $BinDir "qjs.exe")
        Write-Success "Installed qjs.exe to $BinDir"
    }
}

# 8. Final summary
Write-Host ""
Write-Host "=== MuPlayer installed successfully! ===" -ForegroundColor Green
Write-Host ""

if (-not (Get-Command muplayer -ErrorAction SilentlyContinue)) {
    Write-Warn "Open a new terminal window so '$env:USERPROFILE\.local\bin' is refreshed in PATH."
}

Write-Host "Run " -NoNewline
Write-Host "muplayer" -ForegroundColor Cyan -NoNewline
Write-Host " to start listening."
Write-Host ""
