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
        LIBMPV_EXT="so.2"
        DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/MuPlayer"
        ;;
    Darwin)
        OS_TAG="macos"
        LIBMPV_NAME="libmpv.dylib"
        LIBMPV_EXT="dylib"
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
LIBMPV_ASSET="libmpv-${OS_TAG}-${ARCH_TAG}.${LIBMPV_EXT}"
QJS_ASSET="qjs-${OS_TAG}-${ARCH_TAG}"

download_asset() {
    local asset_name="$1"
    local dest_path="$2"

    local tmp_dir
    tmp_dir="$(mktemp -d)"
    local tmp_file="${tmp_dir}/${asset_name}"
    if ! curl -fSL --progress-bar "${RELEASE_BASE_URL}/${asset_name}" -o "$tmp_file" || [ ! -s "$tmp_file" ]; then
        rm -rf "$tmp_dir"
        fail "Failed to download ${asset_name}."
    fi
    mv -f "$tmp_file" "$dest_path"
    rm -rf "$tmp_dir"
}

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

# 4. Ensure official repo-managed assets (libmpv + qjs)
HAS_AUDIO=false
if [ -f "$LIBS_DIR/$LIBMPV_NAME" ]; then
    HAS_AUDIO=true
fi

HAS_JS=false
if [ -x "$BIN_DIR/qjs" ]; then
    HAS_JS=true
fi

if [ "$HAS_AUDIO" = false ] || [ "$HAS_JS" = false ]; then
    if [ "$HAS_AUDIO" = false ]; then
        info "\nDownloading ${LIBMPV_ASSET} to ${LIBS_DIR}..."
        mkdir -p "$LIBS_DIR"
        download_asset "$LIBMPV_ASSET" "${LIBS_DIR}/${LIBMPV_NAME}"
        success "Installed ${LIBMPV_NAME}"
    else
        success "Official libmpv already installed in ${LIBS_DIR}"
    fi

    if [ "$HAS_JS" = false ]; then
        info "\nDownloading ${QJS_ASSET} to ${BIN_DIR}..."
        mkdir -p "$BIN_DIR"
        download_asset "$QJS_ASSET" "${BIN_DIR}/qjs"
        chmod +x "${BIN_DIR}/qjs"
        success "Installed qjs"
    else
        success "Official qjs already installed in ${BIN_DIR}"
    fi
else
    success "Official libmpv already installed in ${LIBS_DIR}"
    success "Official qjs already installed in ${BIN_DIR}"
fi

printf "\n%b\n" "${BOLD}${GREEN}=== Dev environment ready! ===${RESET}"
printf "Run %b to launch, or %b to run tests.\n\n" "${CYAN}uv run muplayer${RESET}" "${CYAN}uv run pytest${RESET}"
