$ErrorActionPreference = "Stop"

$Repo = "vinifreittas/MuPlayer"
$ReleaseBaseUrl = "https://github.com/$Repo/releases/latest/download"

function Write-Info($msg)    { Write-Host $msg -ForegroundColor Cyan }
function Write-Success($msg) { Write-Host "✓ $msg" -ForegroundColor Green }
function Write-Fail($msg)    { Write-Host "✗ $msg" -ForegroundColor Red; exit 1 }

if (-not (Test-Path "pyproject.toml")) {
    Write-Fail "Run this script from the root of the MuPlayer repository."
}

$Arch = $env:PROCESSOR_ARCHITECTURE
if ($Arch -ne "AMD64") {
    Write-Fail "Unsupported Windows architecture: $Arch (only x86_64/AMD64 precompiled assets are currently published)."
}

$DataDir = Join-Path $env:LOCALAPPDATA "vinifreittas\MuPlayer"
$BinDir  = Join-Path $DataDir "bin"
$LibsDir = Join-Path $DataDir "libs"
$LibMpvName = "libmpv-2.dll"
$QjsAsset   = "qjs-windows-x86_64.exe"

Write-Host ""
Write-Host "=== MuPlayer Developer Setup ===" -ForegroundColor Cyan
Write-Host ""

# 1. Ensure uv is installed
$UvLocalBin = Join-Path $env:USERPROFILE ".local\bin\uv.exe"
$UvCargoBin = Join-Path $env:USERPROFILE ".cargo\bin\uv.exe"
if (-not (Get-Command uv -ErrorAction SilentlyContinue) -and -not (Test-Path $UvLocalBin) -and -not (Test-Path $UvCargoBin)) {
    Write-Info "Installing uv..."
    Invoke-Expression (Invoke-RestMethod -Uri "https://astral.sh/uv/install.ps1")
}
$env:PATH = "$(Join-Path $env:USERPROFILE '.local\bin');$(Join-Path $env:USERPROFILE '.cargo\bin');$env:PATH"

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Fail "'uv' not found in PATH after installation."
}
Write-Success "uv available ($(& uv --version))"

# 2. Sync Python & dev dependencies
Write-Info "`nSyncing Python and dev dependencies..."
& uv sync
if ($LASTEXITCODE -ne 0) { Write-Fail "uv sync failed." }
Write-Success "Dependencies synced"

# 3. Install pre-commit hooks
Write-Info "`nInstalling pre-commit hooks..."
& uv run pre-commit install
if ($LASTEXITCODE -ne 0) { Write-Fail "pre-commit install failed." }
Write-Success "Pre-commit hooks installed"

$LibMpvAsset = "libmpv-windows-x86_64.dll"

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

# 4. Ensure official repo-managed assets (libmpv + qjs)
$HasAudio = Test-Path (Join-Path $LibsDir $LibMpvName)
$HasJs    = Test-Path (Join-Path $BinDir "qjs.exe")

if (-not $HasAudio -or -not $HasJs) {
    if (-not $HasAudio) {
        Write-Info "`nDownloading $LibMpvAsset to $LibsDir..."
        New-Item -ItemType Directory -Force -Path $LibsDir | Out-Null
        Install-Asset $LibMpvAsset (Join-Path $LibsDir $LibMpvName)
        Write-Success "Installed $LibMpvName"
    } else {
        Write-Success "Official libmpv already installed in $LibsDir"
    }

    if (-not $HasJs) {
        Write-Info "`nDownloading $QjsAsset to $BinDir..."
        New-Item -ItemType Directory -Force -Path $BinDir | Out-Null
        Install-Asset $QjsAsset (Join-Path $BinDir "qjs.exe")
        Write-Success "Installed qjs.exe"
    } else {
        Write-Success "Official qjs already installed in $BinDir"
    }
} else {
    Write-Success "Official libmpv already installed in $LibsDir"
    Write-Success "Official qjs already installed in $BinDir"
}

Write-Host ""
Write-Host "=== Dev environment ready! ===" -ForegroundColor Green
Write-Host "Run 'uv run muplayer' to launch, or 'uv run pytest' to run tests."
Write-Host ""
