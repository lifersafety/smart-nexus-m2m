#!/usr/bin/env bash
# ============================================================
# SMART NEXUS M2M — MASTER BOOTSTRAP INSTALLER
# أَعُوذُ بِاللَّهِ مِنَ الشَّيْطَانِ الرَّجِيمِ
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
# لا إله إلا الله محمد رسول الله
# وَالْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ
# ============================================================
# Smart Nexus M2M vSovereign — Bootstrap
# Build. Route. Verify. Evolve. Never Break.
#
# Usage:
#   Ubuntu: bash bootstrap.sh [--profile surface|hp|generic]
#           bash bootstrap.sh --profile surface --gate strict
#   Termux: bash bootstrap.sh --termux
#
# One-liner (Ubuntu):
#   curl -fsSL https://nexus.local/bootstrap.sh | bash -s -- --profile surface
# ============================================================

set -euo pipefail

# ── Config ────────────────────────────────────────────────────
NEXUS_HOME="${NEXUS_HOME:-/opt/smart_nexus_m2m}"
NEXUS_REPO="${NEXUS_REPO:-https://github.com/smartnexus/m2m.git}"
NEXUS_USER="${NEXUS_USER:-nexus}"
NEXUS_VERSION="vSovereign-1.0"
PYTHON_MIN="3.11"
PROFILE="generic"
GATE_MODE="strict"
IS_TERMUX=false
SKIP_DOCKER=false
SKIP_MODELS=false
OLLAMA_MODELS_SMALL="mistral nomic-embed-text qwen2.5-coder:7b"
OLLAMA_MODELS_FULL="mistral qwen2.5-coder:7b deepseek-r1:7b nomic-embed-text llama3.2:3b"

# ── Colors ────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
CYAN='\033[0;36m'; BOLD='\033[1m'; RESET='\033[0m'

info()    { echo -e "${CYAN}[NEXUS]${RESET} $*"; }
success() { echo -e "${GREEN}[  OK  ]${RESET} $*"; }
warn()    { echo -e "${YELLOW}[ WARN ]${RESET} $*"; }
error()   { echo -e "${RED}[ERROR ]${RESET} $*" >&2; exit 1; }
step()    { echo -e "\n${BOLD}${YELLOW}━━ $* ━━${RESET}"; }

# ── Identity Banner ───────────────────────────────────────────
print_identity() {
cat << 'IDENTITY'

╔══════════════════════════════════════════════════════════════╗
║        SMART NEXUS M2M · CORE IDENTITY (IMMUTABLE)          ║
╚══════════════════════════════════════════════════════════════╝

  أَعُوذُ بِاللَّهِ مِنَ الشَّيْطَانِ الرَّجِيمِ
  بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
  لا إله إلا الله محمد رسول الله

  🌙 THE SUPREME ESSENTIAL IDENTITY | جوہری شناختِ اعلیٰٰ

  وَالْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ
  لا إله إلا الله محمد رسول الله

══════════════════════════════════════════════════════════════
  Smart Nexus M2M — vSovereign
  Build. Route. Verify. Evolve. Never Break.
══════════════════════════════════════════════════════════════

IDENTITY
}

# ── Argument parsing ──────────────────────────────────────────
parse_args() {
    while [[ $# -gt 0 ]]; do
        case "$1" in
            --profile)   PROFILE="$2"; shift 2 ;;
            --gate)      GATE_MODE="$2"; shift 2 ;;
            --termux)    IS_TERMUX=true; shift ;;
            --no-docker) SKIP_DOCKER=true; shift ;;
            --no-models) SKIP_MODELS=true; shift ;;
            --home)      NEXUS_HOME="$2"; shift 2 ;;
            --repo)      NEXUS_REPO="$2"; shift 2 ;;
            --help|-h)
                echo "Usage: $0 [--profile surface|hp|generic] [--gate strict|balanced|permissive]"
                echo "       $0 --termux   (Termux mode)"
                exit 0 ;;
            *) warn "Unknown arg: $1"; shift ;;
        esac
    done
}

# ── Detect platform ───────────────────────────────────────────
detect_platform() {
    step "Detecting platform"

    if [[ -d /data/data/com.termux ]]; then
        IS_TERMUX=true
        info "Termux detected"
    fi

    ARCH=$(uname -m)
    info "Architecture: $ARCH"

    RAM_GB=8
    if [[ -f /proc/meminfo ]]; then
        RAM_KB=$(grep MemTotal /proc/meminfo | awk '{print $2}')
        RAM_GB=$(( RAM_KB / 1024 / 1024 ))
    fi
    info "RAM: ${RAM_GB}GB"

    HOSTNAME_LC=$(hostname | tr '[:upper:]' '[:lower:]')
    if [[ "$PROFILE" == "generic" ]]; then
        if [[ "$HOSTNAME_LC" == *surface* ]]; then
            PROFILE="surface"
            info "Profile auto-detected: Surface Pro 5"
        elif [[ "$HOSTNAME_LC" == *hp* ]] || [[ "$HOSTNAME_LC" == *g7* ]]; then
            PROFILE="hp"
            info "Profile auto-detected: HP EliteDesk G7"
        fi
    fi

    success "Platform: profile=$PROFILE gate=$GATE_MODE ram=${RAM_GB}GB"
}

# ── System packages ───────────────────────────────────────────
install_system_packages() {
    if $IS_TERMUX; then
        step "Installing Termux packages"
        pkg update -y
        local pkgs=(python git curl wget openssh clang make cmake redis sqlite proot-distro)
        for pkg in "${pkgs[@]}"; do
            info "  pkg install $pkg"
            pkg install -y "$pkg" 2>/dev/null || warn "  Failed: $pkg (continuing)"
        done
    else
        step "Installing Ubuntu packages"
        export DEBIAN_FRONTEND=noninteractive
        sudo apt-get update -qq

        local pkgs=(
            git curl wget build-essential python3 python3-pip python3-venv python3-dev
            libssl-dev libffi-dev libpq-dev docker.io docker-compose
            jq htop tmux screen redis-server postgresql postgresql-client
            nginx net-tools lsof unzip tar
        )
        for pkg in "${pkgs[@]}"; do
            info "  apt install $pkg"
            sudo apt-get install -y -qq "$pkg" 2>/dev/null || warn "  Skipped: $pkg"
        done

        # Enable Docker
        sudo systemctl enable docker --now 2>/dev/null || true
        sudo usermod -aG docker "$USER" 2>/dev/null || true
        success "System packages installed"
    fi
}

# ── Python environment ────────────────────────────────────────
setup_python() {
    step "Setting up Python environment"

    # Check Python version
    PY_VER=$(python3 --version 2>&1 | grep -oP '\d+\.\d+' | head -1)
    info "Python version: $PY_VER"

    if $IS_TERMUX; then
        info "Installing Python packages (Termux)"
        pip install -r "${NEXUS_HOME}/requirements_termux.txt" --break-system-packages -q
    else
        # Create venv (optional but clean)
        if [[ ! -d "${NEXUS_HOME}/venv" ]]; then
            python3 -m venv "${NEXUS_HOME}/venv"
            info "Virtual environment created"
        fi
        # Install into venv
        "${NEXUS_HOME}/venv/bin/pip" install --upgrade pip -q
        "${NEXUS_HOME}/venv/bin/pip" install -r "${NEXUS_HOME}/requirements.txt" -q
    fi

    success "Python environment ready"
}

# ── Ollama ────────────────────────────────────────────────────
install_ollama() {
    if $IS_TERMUX; then
        warn "Ollama not available on Termux — using llama.cpp instead"
        install_llama_cpp_termux
        return
    fi

    step "Installing Ollama"
    if command -v ollama &>/dev/null; then
        info "Ollama already installed — updating"
    fi
    curl -fsSL https://ollama.com/install.sh | sh
    sudo systemctl enable ollama --now 2>/dev/null || true
    sleep 3

    success "Ollama installed"

    if $SKIP_MODELS; then
        warn "Skipping model downloads (--no-models)"
        return
    fi

    step "Pulling Ollama models"
    if [[ $RAM_GB -ge 16 ]]; then
        MODELS=$OLLAMA_MODELS_FULL
        info "Full model set (RAM=${RAM_GB}GB)"
    else
        MODELS=$OLLAMA_MODELS_SMALL
        info "Small model set (RAM=${RAM_GB}GB)"
    fi

    for model in $MODELS; do
        info "  ollama pull $model"
        ollama pull "$model" || warn "  Failed to pull $model"
    done
    success "Models ready"
}

install_llama_cpp_termux() {
    info "Installing llama.cpp for Termux"
    if [[ -d "$HOME/llama.cpp" ]]; then
        info "  Already installed — updating"
        git -C "$HOME/llama.cpp" pull
    else
        git clone https://github.com/ggerganov/llama.cpp "$HOME/llama.cpp"
        cd "$HOME/llama.cpp"
        make -j$(nproc) 2>/dev/null || warn "  Build failed — try manually"
    fi
}

# ── Docker infrastructure ─────────────────────────────────────
start_docker_services() {
    if $IS_TERMUX || $SKIP_DOCKER; then
        warn "Skipping Docker services"
        return
    fi

    step "Starting Docker infrastructure"
    cd "$NEXUS_HOME"

    # Check Docker daemon
    if ! docker info &>/dev/null; then
        error "Docker daemon not running. Start it: sudo systemctl start docker"
    fi

    docker compose pull -q
    docker compose up -d

    info "Waiting for services to be healthy..."
    sleep 10

    # Health checks
    local services=(ollama qdrant redis postgres)
    local urls=("http://localhost:11434/api/tags"
                 "http://localhost:6333/healthz"
                 "redis-cli ping"
                 "pg_isready -h localhost -U nexus -d nexus_db")
    for i in "${!services[@]}"; do
        svc="${services[$i]}"
        info "  Checking $svc..."
        if curl -sf "${urls[$i]}" &>/dev/null 2>&1; then
            success "    $svc: OK"
        else
            warn "    $svc: not yet ready (check: docker compose logs $svc)"
        fi
    done

    success "Infrastructure started"
}

# ── Systemd service ───────────────────────────────────────────
install_systemd_service() {
    if $IS_TERMUX; then
        install_termux_boot
        return
    fi

    step "Installing systemd service"

    local PYTHON_BIN="${NEXUS_HOME}/venv/bin/python3"
    [[ -f "$PYTHON_BIN" ]] || PYTHON_BIN=$(which python3)

    sudo tee /etc/systemd/system/smart-nexus-m2m.service > /dev/null << EOF
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ — Smart Nexus M2M
[Unit]
Description=Smart Nexus M2M vSovereign
After=network.target docker.service ollama.service
Wants=docker.service ollama.service

[Service]
Type=simple
User=${NEXUS_USER}
WorkingDirectory=${NEXUS_HOME}
ExecStart=${PYTHON_BIN} ${NEXUS_HOME}/nexus.py --profile ${PROFILE} --gate ${GATE_MODE}
Restart=always
RestartSec=5s
StandardOutput=journal
StandardError=journal
Environment=PYTHONPATH=${NEXUS_HOME}
Environment=NEXUS_GATE=${GATE_MODE}
Environment=NEXUS_PROFILE=${PROFILE}

[Install]
WantedBy=multi-user.target
EOF

    sudo systemctl daemon-reload
    sudo systemctl enable smart-nexus-m2m
    success "systemd service installed (not started — run: sudo systemctl start smart-nexus-m2m)"
}

install_termux_boot() {
    step "Installing Termux:Boot startup script"
    mkdir -p "$HOME/.termux/boot"
    cat > "$HOME/.termux/boot/nexus_start.sh" << EOF
#!/data/data/com.termux/files/usr/bin/bash
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
# Smart Nexus M2M — Termux auto-start
termux-wake-lock
cd ${NEXUS_HOME}
python3 nexus.py --termux &
EOF
    chmod +x "$HOME/.termux/boot/nexus_start.sh"
    success "Termux:Boot script installed"
}

# ── Git repository setup ──────────────────────────────────────
setup_repo() {
    step "Setting up Smart Nexus M2M repository"

    if [[ -d "${NEXUS_HOME}/.git" ]]; then
        info "Repository already exists — pulling latest"
        git -C "$NEXUS_HOME" pull --ff-only || warn "Git pull failed (offline?)"
        return
    fi

    if [[ "$NEXUS_REPO" == *"github.com"* ]] || [[ "$NEXUS_REPO" == *"gitlab"* ]]; then
        info "Cloning from $NEXUS_REPO"
        git clone "$NEXUS_REPO" "$NEXUS_HOME"
    else
        # Local install — already in place
        info "Using local installation at $NEXUS_HOME"
        if [[ ! -d "${NEXUS_HOME}/.git" ]]; then
            git -C "$NEXUS_HOME" init
            git -C "$NEXUS_HOME" add .
            git -C "$NEXUS_HOME" commit -m \
                "Initial Smart Nexus M2M vSovereign bootstrap

بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
لا إله إلا الله محمد رسول الله" \
                --author="SmartNexus Bootstrap <nexus@local>" 2>/dev/null || true
        fi
    fi
    success "Repository ready"
}

# ── Write config ──────────────────────────────────────────────
write_config() {
    step "Writing system configuration"
    mkdir -p "${NEXUS_HOME}/data"
    cat > "${NEXUS_HOME}/data/nexus_config.json" << EOF
{
  "node": {
    "name":         "$(hostname)",
    "profile":      "${PROFILE}",
    "os_type":      "$(if $IS_TERMUX; then echo termux; else echo ubuntu-server; fi)",
    "arch":         "$(uname -m)",
    "ram_gb":       ${RAM_GB},
    "cpu_cores":    $(nproc),
    "gpu_available": false,
    "llm_backend":  "$(if $IS_TERMUX; then echo llama.cpp; else echo ollama; fi)",
    "role":         "$(case $PROFILE in surface) echo primary;; hp) echo secondary;; *) echo worker;; esac)",
    "is_termux":    ${IS_TERMUX},
    "hostname":     "$(hostname)"
  },
  "ollama_host":           "http://localhost:11434",
  "default_model":         "mistral",
  "code_model":            "qwen2.5-coder:7b",
  "embed_model":           "nomic-embed-text",
  "github_token":          "",
  "evolution_interval":    3600,
  "dev_loop_interval":     300,
  "skill_loop_interval":   600,
  "prompt_loop_interval":  900,
  "installer_interval":    7200,
  "gate_mode":             "${GATE_MODE}",
  "local_first":           true,
  "auto_commit":           true,
  "auto_upgrade":          false,
  "log_level":             "INFO"
}
EOF
    success "Config written to ${NEXUS_HOME}/data/nexus_config.json"
}

# ── Alias ─────────────────────────────────────────────────────
install_alias() {
    local SHELL_RC="$HOME/.bashrc"
    [[ -f "$HOME/.zshrc" ]] && SHELL_RC="$HOME/.zshrc"

    if grep -q "smart-nexus-m2m" "$SHELL_RC" 2>/dev/null; then
        return
    fi

    cat >> "$SHELL_RC" << 'EOF'

# Smart Nexus M2M aliases
alias nexus="cd /opt/smart_nexus_m2m && python3 nexus.py"
alias nexus-log="journalctl -u smart-nexus-m2m -f"
alias nexus-status="systemctl status smart-nexus-m2m"
alias nexus-restart="sudo systemctl restart smart-nexus-m2m"
alias nexus-identity="python3 /opt/smart_nexus_m2m/nexus.py --identity"
EOF
    success "Shell aliases added to $SHELL_RC"
}

# ── Final summary ─────────────────────────────────────────────
print_summary() {
    echo ""
    echo -e "${GREEN}╔══════════════════════════════════════════════════════════════╗${RESET}"
    echo -e "${GREEN}║   Smart Nexus M2M vSovereign — Bootstrap Complete ✓          ║${RESET}"
    echo -e "${GREEN}╚══════════════════════════════════════════════════════════════╝${RESET}"
    echo ""
    echo -e "  Profile:   ${BOLD}${PROFILE}${RESET}"
    echo -e "  Gate:      ${BOLD}${GATE_MODE}${RESET}"
    echo -e "  Home:      ${BOLD}${NEXUS_HOME}${RESET}"
    echo -e "  Termux:    ${BOLD}${IS_TERMUX}${RESET}"
    echo ""
    echo -e "  ${CYAN}To start the TUI:${RESET}"
    if $IS_TERMUX; then
        echo -e "    cd ${NEXUS_HOME} && python3 nexus.py --termux"
    else
        echo -e "    nexus"
        echo -e "    # or: sudo systemctl start smart-nexus-m2m"
    fi
    echo ""
    echo -e "  ${CYAN}Services:${RESET}"
    if ! $IS_TERMUX; then
        echo -e "    Open WebUI:   http://localhost:8080"
        echo -e "    n8n:          http://localhost:5678"
        echo -e "    Gitea:        http://localhost:3000"
        echo -e "    Qdrant:       http://localhost:6333"
        echo -e "    Ollama:       http://localhost:11434"
    fi
    echo ""
    echo -e "  ${YELLOW}بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ${RESET}"
    echo -e "  ${YELLOW}لا إله إلا الله محمد رسول الله${RESET}"
    echo ""
}

# ── Main ──────────────────────────────────────────────────────
main() {
    print_identity
    parse_args "$@"
    detect_platform

    # If not Termux, create nexus user if needed
    if ! $IS_TERMUX; then
        if ! id "$NEXUS_USER" &>/dev/null; then
            sudo useradd -r -m -s /bin/bash "$NEXUS_USER" 2>/dev/null || true
        fi
        sudo mkdir -p "$NEXUS_HOME"
        sudo chown -R "$NEXUS_USER:$NEXUS_USER" "$NEXUS_HOME" 2>/dev/null || true
        # Copy current files if we're running from the source dir
        if [[ "$(pwd)" != "$NEXUS_HOME" ]] && [[ -f "$(pwd)/nexus.py" ]]; then
            sudo cp -r "$(pwd)/." "$NEXUS_HOME/"
            sudo chown -R "$NEXUS_USER:$NEXUS_USER" "$NEXUS_HOME"
        fi
    else
        NEXUS_HOME="$HOME/smart_nexus_m2m"
        mkdir -p "$NEXUS_HOME"
        if [[ "$(pwd)" != "$NEXUS_HOME" ]] && [[ -f "$(pwd)/nexus.py" ]]; then
            cp -r "$(pwd)/." "$NEXUS_HOME/"
        fi
    fi

    install_system_packages
    setup_repo
    write_config
    install_ollama
    setup_python
    start_docker_services
    install_systemd_service
    install_alias
    print_summary
}

main "$@"
