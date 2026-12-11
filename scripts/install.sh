#!/usr/bin/env bash
set -euo pipefail

REPO="vinifreittas/MuPlayer"
REPO_URL="https://github.com/${REPO}.git"
RELEASE_BASE_URL="https://github.com/${REPO}/releases/latest/download"

AUTO_YES=false

for arg in "$@"; do
    case "$arg" in
        -y|--yes)
            AUTO_YES=true
            ;;
        -h|--help)
            cat <<'EOF'
MuPlayer Plug-and-Play Installer (Linux & macOS)

Usage:
  curl -fsSL https://vinifreittas.github.io/MuPlayer/install.sh | bash
  curl -fsSL https://vinifreittas.github.io/MuPlayer/install.sh | bash -s -- --yes

Options:
  -y, --yes    Skip confirmation prompt and install automatically
  -h, --help   Show this help message
EOF
            exit 0
            ;;
        *)
            echo "Unknown option: $arg" >&2
            echo "Run with --help for usage." >&2
            exit 1
            ;;
    esac
done

if [ -t 1 ]; then
    BOLD='\033[1m'
    CYAN='\033[0;36m'
    GREEN='\033[0;32m'
    YELLOW='\033[0;33m'
    RED='\033[0;31m'
    DIM='\033[2m'
    RESET='\033[0m'
else
    BOLD=''
    CYAN=''
    GREEN=''
    YELLOW=''
    RED=''
    DIM=''
    RESET=''
fi

info()    { printf "%b\n" "${CYAN}$*${RESET}"; }
success() { printf "%b\n" "${GREEN}✓ $*${RESET}"; }
warn()    { printf "%b\n" "${YELLOW}! $*${RESET}"; }
fail()    { printf "%b\n" "${RED}✗ $*${RESET}" >&2; exit 1; }

if ! command -v curl >/dev/null 2>&1; then
    fail "'curl' is required to run this installer."
fi

# 1. Detect OS and Architecture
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
        fail "Unsupported operating system: $OS_RAW (use install.ps1 on Windows)."
        ;;
esac

case "$ARCH_RAW" in
    x86_64|amd64)
        ARCH_TAG="x86_64"
        ;;
    arm64|aarch64)
        ARCH_TAG="arm64"
        ;;
    *)
        fail "Unsupported CPU architecture: $ARCH_RAW"
        ;;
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

# 2. Detect existing dependencies (repo-managed only)
HAS_UV=false
if command -v uv >/dev/null 2>&1 || [ -x "$HOME/.local/bin/uv" ] || [ -x "$HOME/.cargo/bin/uv" ]; then
    HAS_UV=true
fi

HAS_AUDIO=false
if [ -f "$LIBS_DIR/$LIBMPV_NAME" ]; then
    HAS_AUDIO=true
fi

HAS_JS=false
if [ -x "$BIN_DIR/qjs" ]; then
    HAS_JS=true
fi

# 3. Display installation plan
printf "\n%b\n\n" "${BOLD}${CYAN}=== MuPlayer Installer ===${RESET}"
printf "  System:       %s (%s)\n" "$OS_RAW" "$ARCH_TAG"
printf "  Data dir:     %s\n\n" "$DATA_DIR"

if [ "$HAS_UV" = true ]; then
    success "uv package manager: already installed"
else
    warn "uv package manager: missing (will install)"
fi

if [ "$HAS_AUDIO" = true ]; then
    success "Official libmpv: already installed in ${LIBS_DIR}"
else
    warn "Official libmpv: missing (will download ${LIBMPV_ASSET} to ${LIBS_DIR})"
fi

if [ "$HAS_JS" = true ]; then
    success "Official qjs: already installed in ${BIN_DIR}"
else
    warn "Official qjs: missing (will download ${QJS_ASSET} to ${BIN_DIR})"
fi

printf "  %b\n\n" "${DIM}MuPlayer CLI/TUI will be installed/updated via 'uv tool install'.${RESET}"

# 4. Single confirmation prompt
if [ "$AUTO_YES" = false ]; then
    if [ -r /dev/tty ]; then
        printf "Proceed with installation? [Y/n] " > /dev/tty
        IFS= read -r REPLY < /dev/tty || REPLY="n"
        case "${REPLY:-Y}" in
            [Yy]|[Yy][Ee][Ss]|"")
                ;;
            *)
                echo "Installation cancelled."
                exit 0
                ;;
        esac
    else
        fail "No interactive terminal detected for confirmation. Re-run with '--yes' (e.g., bash -s -- --yes)."
    fi
fi

# 5. Install uv if missing
if [ "$HAS_UV" = false ]; then
    info "\nInstalling uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
fi

export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"

if ! command -v uv >/dev/null 2>&1; then
    fail "'uv' installation succeeded but 'uv' was not found in PATH."
fi

# 6. Install / update MuPlayer via uv tool
info "\nInstalling MuPlayer via uv..."
uv tool install --reinstall "$REPO_URL"

# 7. Download missing official assets (user-local)
if [ "$HAS_AUDIO" = false ] || [ "$HAS_JS" = false ]; then
    if [ "$HAS_AUDIO" = false ]; then
        info "\nDownloading ${LIBMPV_ASSET}..."
        mkdir -p "$LIBS_DIR"
        download_asset "$LIBMPV_ASSET" "${LIBS_DIR}/${LIBMPV_NAME}"
        success "Installed ${LIBMPV_NAME} to ${LIBS_DIR}"
    fi

    if [ "$HAS_JS" = false ]; then
        info "\nDownloading ${QJS_ASSET}..."
        mkdir -p "$BIN_DIR"
        download_asset "$QJS_ASSET" "${BIN_DIR}/qjs"
        chmod +x "${BIN_DIR}/qjs"
        success "Installed qjs to ${BIN_DIR}"
    fi
fi

# 8. Final summary
printf "\n%b\n\n" "${BOLD}${GREEN}=== MuPlayer installed successfully! ===${RESET}"

if ! command -v muplayer >/dev/null 2>&1; then
    warn "Reload your shell (e.g. 'source ~/.bashrc' or 'source ~/.zshrc') or open a new terminal so '~/.local/bin' is in PATH."
fi

printf "Run %b to start listening.\n\n" "${BOLD}${CYAN}muplayer${RESET}"
