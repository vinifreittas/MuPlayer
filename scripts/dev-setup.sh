#!/usr/bin/env bash
set -euo pipefail

REPO="vinifreittas/MuPlayer"
RELEASE_BASE_URL="https://github.com/${REPO}/releases/latest/download"

if [ -t 1 ]; then
    BOLD='\033[1m'
    CYAN='\033[0;36m'
    GREEN='\033[0;32m'
    YELLOW='\033[0;33m'
    RED='\033[0;31m'
    RESET='\033[0m'
else
    BOLD=''
    CYAN=''
    GREEN=''
    YELLOW=''
    RED=''
    RESET=''
fi

info()    { printf "%b\n" "${CYAN}$*${RESET}"; }
success() { printf "%b\n" "${GREEN}✓ $*${RESET}"; }
warn()    { printf "%b\n" "${YELLOW}! $*${RESET}"; }
fail()    { printf "%b\n" "${RED}✗ $*${RESET}" >&2; exit 1; }

if [ ! -f "pyproject.toml" ]; then
    fail "Run this script from the root of the MuPlayer repository."
fi

if ! command -v curl >/dev/null 2>&1; then
    fail "'curl' is required to run this setup script."
fi

OS_RAW="$(uname -s)"
ARCH_RAW="$(uname -m)"

case "$OS_RAW" in
    Linux)
        OS_TAG="linux"
        LIBMPV_NAME="libmpv.so.2"
        DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/MuPlayer"
        ;;
    Darwin)
        OS_TAG="macos"
        LIBMPV_NAME="libmpv.dylib"
        DATA_DIR="$HOME/Library/Application Support/MuPlayer"
        ;;
    *)
        fail "Unsupported OS: $OS_RAW (use scripts/dev-setup.ps1 on Windows)."
        ;;
esac

case "$ARCH_RAW" in
    x86_64|amd64) ARCH_TAG="x86_64" ;;
    arm64|aarch64) ARCH_TAG="arm64" ;;
    *) fail "Unsupported CPU architecture: $ARCH_RAW" ;;
esac

BIN_DIR="$DATA_DIR/bin"
LIBS_DIR="$DATA_DIR/libs"

printf "\n%b\n\n" "${BOLD}${CYAN}=== MuPlayer Developer Setup ===${RESET}"

# 1. Ensure uv is installed
if ! command -v uv >/dev/null 2>&1 && [ ! -x "$HOME/.local/bin/uv" ] && [ ! -x "$HOME/.cargo/bin/uv" ]; then
    info "Installing uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
fi
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"

if ! command -v uv >/dev/null 2>&1; then
    fail "'uv' not found in PATH after installation."
fi
success "uv available ($(uv --version))"

# 2. Sync Python & dev dependencies
info "\nSyncing Python and dev dependencies..."
uv sync
success "Dependencies synced"

# 3. Install pre-commit hooks
info "\nInstalling pre-commit hooks..."
uv run pre-commit install
success "Pre-commit hooks installed"

# 4. Ensure audio engine (libmpv)
HAS_AUDIO=false
if [ -f "$LIBS_DIR/$LIBMPV_NAME" ] || command -v mpv >/dev/null 2>&1 || command -v vlc >/dev/null 2>&1; then
    HAS_AUDIO=true
elif [ "$OS_TAG" = "linux" ] && command -v ldconfig >/dev/null 2>&1 && ldconfig -p 2>/dev/null | grep -qE 'libmpv\.so|libvlc\.so'; then
    HAS_AUDIO=true
elif [ "$OS_TAG" = "macos" ]; then
    for candidate in "/opt/homebrew/lib/libmpv.dylib" "/usr/local/lib/libmpv.dylib" "/opt/homebrew/lib/libvlc.dylib" "/usr/local/lib/libvlc.dylib"; do
        if [ -f "$candidate" ]; then
            HAS_AUDIO=true
            break
        fi
    done
fi

if [ "$HAS_AUDIO" = true ]; then
    success "Audio engine (mpv/vlc) already available"
else
    info "\nDownloading ${LIBMPV_NAME} to ${LIBS_DIR}..."
    mkdir -p "$LIBS_DIR"
    curl -fSL --progress-bar "${RELEASE_BASE_URL}/${LIBMPV_NAME}" -o "${LIBS_DIR}/${LIBMPV_NAME}"
    success "Installed ${LIBMPV_NAME}"
fi

# 5. Ensure JS runtime (qjs)
HAS_JS=false
if [ -x "$BIN_DIR/qjs" ]; then
    HAS_JS=true
else
    for runtime in qjs node deno bun; do
        if command -v "$runtime" >/dev/null 2>&1; then
            HAS_JS=true
            break
        fi
    done
fi

if [ "$HAS_JS" = true ]; then
    success "JavaScript runtime already available"
else
    QJS_ASSET="qjs-${OS_TAG}-${ARCH_TAG}"
    info "\nDownloading ${QJS_ASSET} to ${BIN_DIR}..."
    mkdir -p "$BIN_DIR"
    curl -fSL --progress-bar "${RELEASE_BASE_URL}/${QJS_ASSET}" -o "${BIN_DIR}/qjs"
    chmod +x "${BIN_DIR}/qjs"
    success "Installed qjs"
fi

printf "\n%b\n" "${BOLD}${GREEN}=== Dev environment ready! ===${RESET}"
printf "Run %b to launch, or %b to run tests.\n\n" "${CYAN}uv run muplayer${RESET}" "${CYAN}uv run pytest${RESET}"
