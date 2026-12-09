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
        DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/MuPlayer"
        ;;
    Darwin)
        OS_TAG="macos"
        LIBMPV_NAME="libmpv.dylib"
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

# 2. Detect existing dependencies
HAS_UV=false
if command -v uv >/dev/null 2>&1 || [ -x "$HOME/.local/bin/uv" ] || [ -x "$HOME/.cargo/bin/uv" ]; then
    HAS_UV=true
fi

HAS_AUDIO=false
if [ -f "$LIBS_DIR/$LIBMPV_NAME" ] || command -v mpv >/dev/null 2>&1 || command -v vlc >/dev/null 2>&1; then
    HAS_AUDIO=true
elif [ "$OS_TAG" = "linux" ]; then
    if command -v ldconfig >/dev/null 2>&1 && ldconfig -p 2>/dev/null | grep -qE 'libmpv\.so|libvlc\.so'; then
        HAS_AUDIO=true
    fi
elif [ "$OS_TAG" = "macos" ]; then
    for candidate in \
        "/opt/homebrew/lib/libmpv.dylib" \
        "/usr/local/lib/libmpv.dylib" \
        "/opt/homebrew/lib/libvlc.dylib" \
        "/usr/local/lib/libvlc.dylib"; do
        if [ -f "$candidate" ]; then
            HAS_AUDIO=true
            break
        fi
    done
fi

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
    success "Audio engine (mpv/vlc): already available"
else
    warn "Audio engine (libmpv): missing (will download ${LIBMPV_NAME} to ${LIBS_DIR})"
fi

if [ "$HAS_JS" = true ]; then
    success "JavaScript runtime: already available"
else
    warn "JavaScript runtime (qjs): missing (will download qjs-${OS_TAG}-${ARCH_TAG} to ${BIN_DIR})"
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

# 7. Download missing system dependencies (user-local, no sudo required)
if [ "$HAS_AUDIO" = false ]; then
    info "\nDownloading ${LIBMPV_NAME}..."
    mkdir -p "$LIBS_DIR"
    curl -fSL --progress-bar "${RELEASE_BASE_URL}/${LIBMPV_NAME}" -o "${LIBS_DIR}/${LIBMPV_NAME}"
    success "Installed ${LIBMPV_NAME} to ${LIBS_DIR}"
fi

if [ "$HAS_JS" = false ]; then
    QJS_ASSET="qjs-${OS_TAG}-${ARCH_TAG}"
    info "\nDownloading ${QJS_ASSET}..."
    mkdir -p "$BIN_DIR"
    curl -fSL --progress-bar "${RELEASE_BASE_URL}/${QJS_ASSET}" -o "${BIN_DIR}/qjs"
    chmod +x "${BIN_DIR}/qjs"
    success "Installed qjs to ${BIN_DIR}"
fi

# 8. Final summary
printf "\n%b\n\n" "${BOLD}${GREEN}=== MuPlayer installed successfully! ===${RESET}"

if ! command -v muplayer >/dev/null 2>&1; then
    warn "Reload your shell (e.g. 'source ~/.bashrc' or 'source ~/.zshrc') or open a new terminal so '~/.local/bin' is in PATH."
fi

printf "Run %b to start listening.\n\n" "${BOLD}${CYAN}muplayer${RESET}"
