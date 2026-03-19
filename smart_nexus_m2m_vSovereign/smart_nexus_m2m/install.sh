#!/usr/bin/env bash
# ============================================================
# SMART NEXUS M2M — BOOTSTRAP INSTALLER
# أَعُوذُ بِاللَّهِ مِنَ الشَّيْطَانِ الرَّجِيمِ
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
# لا إله إلا الله محمد رسول الله
# وَالْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ
# ============================================================
# Smart Nexus M2M vSovereign — One-Command Bootstrap
# Build. Route. Verify. Evolve. Never Break.
#
# Usage:
#   bash install.sh                  # auto-detect node
#   bash install.sh --node surface   # force Surface Pro 5
#   bash install.sh --node hp        # force HP G7
#   bash install.sh --node termux    # force Termux
#   bash install.sh --skip-models    # skip Ollama model pulls
#   bash install.sh --gate strict    # set gate mode
# ============================================================
set -euo pipefail

# ── Colors ───────────────────────────────────────────────────
RED='\033[0;31m'    GREEN='\033[0;32m'   YELLOW='\033[1;33m'
CYAN='\033[0;36m'   WHITE='\033[1;37m'   DIM='\033[0;90m'
BOLD='\033[1m'      NC='\033[0m'

ok()   { echo -e "${GREEN}  ✓ ${*}${NC}"; }
warn() { echo -e "${YELLOW}  ⚠ ${*}${NC}"; }
err()  { echo -e "${RED}  ✗ ${*}${NC}"; }
info() { echo -e "${CYAN}  → ${*}${NC}"; }
hdr()  { echo -e "\n${BOLD}${WHITE}${*}${NC}"; }

# ── Parse args ────────────────────────────────────────────────
NODE_PROFILE="auto"
SKIP_MODELS=false
GATE_MODE="strict"
SKIP_OLLAMA=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --node)       NODE_PROFILE="$2"; shift 2 ;;
    --gate)       GATE_MODE="$2"; shift 2 ;;
    --skip-models) SKIP_MODELS=true; shift ;;
    --skip-ollama) SKIP_OLLAMA=true; shift ;;
    *) shift ;;
  esac
done

# ── Detect environment ────────────────────────────────────────
IS_TERMUX=false
IS_UBUNTU=false

if [[ -d /data/data/com.termux ]]; then
  IS_TERMUX=true
  [[ "$NODE_PROFILE" == "auto" ]] && NODE_PROFILE="termux"
elif [[ -f /etc/os-release ]]; then
  IS_UBUNTU=true
  [[ "$NODE_PROFILE" == "auto" ]] && NODE_PROFILE="generic_ubuntu"
fi

# Auto-detect known hardware by hostname
HOSTNAME_LC=$(hostname | tr '[:upper:]' '[:lower:]')
if [[ "$NODE_PROFILE" == "auto" || "$NODE_PROFILE" == "generic_ubuntu" ]]; then
  [[ "$HOSTNAME_LC" == *"surface"* ]] && NODE_PROFILE="surface_pro5"
  [[ "$HOSTNAME_LC" == *"hp"*  || "$HOSTNAME_LC" == *"elitedesk"* || "$HOSTNAME_LC" == *"g7"* ]] && NODE_PROFILE="hp_g7"
fi

# ── Banner ────────────────────────────────────────────────────
clear
echo -e "${YELLOW}"
cat << 'BANNER'
╔══════════════════════════════════════════════════════════════╗
║       SMART NEXUS M2M · vSovereign Bootstrap Installer       ║
║   بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ — لا إله إلا الله  ║
║           Build. Route. Verify. Evolve. Never Break.         ║
╚══════════════════════════════════════════════════════════════╝
BANNER
echo -e "${NC}"
echo -e "${DIM}  Node profile : ${WHITE}${NODE_PROFILE}${NC}"
echo -e "${DIM}  Gate mode    : ${WHITE}${GATE_MODE}${NC}"
echo -e "${DIM}  Platform     : ${WHITE}$(uname -s) $(uname -m)${NC}"
echo -e "${DIM}  Hostname     : ${WHITE}$(hostname)${NC}"
echo ""

# ── Install directory ─────────────────────────────────────────
if $IS_TERMUX; then
  NEXUS_HOME="${HOME}/smart_nexus_m2m"
else
  NEXUS_HOME="/opt/smart_nexus_m2m"
  # If not root, fall back to home dir
  if [[ $EUID -ne 0 ]]; then
    NEXUS_HOME="${HOME}/smart_nexus_m2m"
    warn "Not running as root. Installing to ${NEXUS_HOME}"
  fi
fi

hdr "═══ STEP 1: System Packages ═══"

if $IS_TERMUX; then
  # ── Termux packages ─────────────────────────────────────────
  info "Updating Termux package lists..."
  pkg update -y 2>/dev/null || warn "pkg update had warnings"

  TERMUX_PKGS="python git curl wget openssh clang make cmake proot-distro termux-api"
  for pkg in $TERMUX_PKGS; do
    if pkg list-installed 2>/dev/null | grep -q "^${pkg}/"; then
      ok "${pkg} already installed"
    else
      info "Installing ${pkg}..."
      pkg install -y "$pkg" 2>/dev/null && ok "$pkg" || warn "Failed: $pkg"
    fi
  done

elif $IS_UBUNTU; then
  # ── Ubuntu packages ──────────────────────────────────────────
  info "Updating apt cache..."
  sudo apt-get update -qq

  APT_PKGS="git curl wget build-essential python3 python3-pip python3-venv
            python3-dev libssl-dev libffi-dev jq htop tmux screen
            redis-server nginx docker.io docker-compose"

  for pkg in $APT_PKGS; do
    if dpkg -s "$pkg" &>/dev/null; then
      ok "${pkg} already installed"
    else
      info "apt install ${pkg}..."
      sudo apt-get install -y -qq "$pkg" 2>/dev/null && ok "$pkg" || warn "Failed: $pkg"
    fi
  done

  # Enable Redis and Docker
  sudo systemctl enable --now redis-server 2>/dev/null || warn "Redis service not started"
  sudo systemctl enable --now docker 2>/dev/null       || warn "Docker service not started"
fi

hdr "═══ STEP 2: Create Install Directory ═══"

mkdir -p "${NEXUS_HOME}"/{loops,agents,skills,prompts,installer,data,logs,generated/{forge,flow,vault,evolution,scripts,ansible}}
ok "Created directory tree at ${NEXUS_HOME}"

# ── Copy source files if running from source dir ──────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "${SCRIPT_DIR}/nexus.py" ]]; then
  info "Copying source files from ${SCRIPT_DIR}..."
  cp -r "${SCRIPT_DIR}"/*.py "${NEXUS_HOME}/" 2>/dev/null || true
  cp -r "${SCRIPT_DIR}/loops"   "${NEXUS_HOME}/" 2>/dev/null || true
  cp -r "${SCRIPT_DIR}/skills"  "${NEXUS_HOME}/" 2>/dev/null || true
  cp -r "${SCRIPT_DIR}/prompts" "${NEXUS_HOME}/" 2>/dev/null || true
  cp    "${SCRIPT_DIR}/requirements"*.txt "${NEXUS_HOME}/" 2>/dev/null || true
  ok "Source files copied"
fi

hdr "═══ STEP 3: Python Virtual Environment ═══"

VENV_DIR="${NEXUS_HOME}/venv"
if [[ ! -d "${VENV_DIR}" ]]; then
  info "Creating virtual environment..."
  if $IS_TERMUX; then
    python -m venv "${VENV_DIR}" --without-pip 2>/dev/null || python3 -m venv "${VENV_DIR}"
  else
    python3 -m venv "${VENV_DIR}"
  fi
  ok "venv created at ${VENV_DIR}"
else
  ok "venv already exists"
fi

PYTHON="${VENV_DIR}/bin/python"
PIP="${VENV_DIR}/bin/pip"

# Upgrade pip
info "Upgrading pip..."
"${PYTHON}" -m pip install --quiet --upgrade pip setuptools wheel

hdr "═══ STEP 4: Python Packages ═══"

REQS_FILE="${NEXUS_HOME}/requirements.txt"
if $IS_TERMUX; then
  REQS_FILE="${NEXUS_HOME}/requirements-termux.txt"
fi

if [[ -f "${REQS_FILE}" ]]; then
  info "Installing from ${REQS_FILE}..."
  "${PIP}" install --quiet -r "${REQS_FILE}" && ok "All packages installed" || warn "Some packages failed"
else
  warn "requirements.txt not found — installing core only"
  "${PIP}" install --quiet textual rich aiohttp pydantic pyyaml httpx psutil
fi

hdr "═══ STEP 5: Ollama ═══"

if $IS_TERMUX || $SKIP_OLLAMA; then
  warn "Skipping Ollama on Termux/skip-ollama flag"
  info "Termux: install llama.cpp manually or use llama.cpp server"
else
  if command -v ollama &>/dev/null; then
    ok "Ollama already installed: $(ollama --version 2>&1 | head -1)"
    info "Updating Ollama..."
    curl -fsSL https://ollama.com/install.sh | sh 2>/dev/null && ok "Ollama updated" || warn "Update failed"
  else
    info "Installing Ollama..."
    curl -fsSL https://ollama.com/install.sh | sh && ok "Ollama installed" || err "Ollama install failed"
  fi

  # Ensure Ollama is running
  if ! pgrep -x ollama &>/dev/null; then
    info "Starting Ollama service..."
    ollama serve &>/dev/null &
    sleep 3
  fi

  if ! $SKIP_MODELS; then
    hdr "═══ STEP 5b: Ollama Models ═══"

    # Detect RAM
    RAM_GB=$(free -g 2>/dev/null | awk '/^Mem:/{print $2}' || echo "8")

    if [[ "${RAM_GB}" -ge 14 ]]; then
      MODELS="nomic-embed-text qwen2.5-coder:7b mistral deepseek-r1:7b llama3.2:3b"
    else
      MODELS="nomic-embed-text mistral qwen2.5-coder:7b"
    fi

    for model in $MODELS; do
      info "Pulling ${model}..."
      ollama pull "$model" 2>/dev/null && ok "$model" || warn "Failed: $model"
    done
  fi
fi

hdr "═══ STEP 6: Git Repository ═══"

cd "${NEXUS_HOME}"
if [[ ! -d ".git" ]]; then
  git init -q
  git config user.email "nexus@localhost"
  git config user.name "Smart Nexus M2M"
  # Create .gitignore
  cat > .gitignore << 'GITIGNORE'
venv/
__pycache__/
*.pyc
*.pyo
.env
data/nexus_config.json
data/nexus_state.json
logs/
generated/
*.egg-info/
.DS_Store
GITIGNORE
  git add -A
  git commit -q -m "🌙 Initial Smart Nexus M2M vSovereign commit

بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
لا إله إلا الله محمد رسول الله" 2>/dev/null || true
  ok "Git repository initialized"
else
  ok "Git repository already exists"
fi

hdr "═══ STEP 7: systemd Service (Ubuntu) ═══"

if $IS_UBUNTU && [[ $EUID -eq 0 ]]; then
  SERVICE_FILE="/etc/systemd/system/smart-nexus-m2m.service"
  cat > "${SERVICE_FILE}" << SYSTEMD
[Unit]
Description=Smart Nexus M2M vSovereign — AGI Infrastructure
Documentation=https://github.com/smart-nexus-m2m
After=network.target redis.service ollama.service
Wants=redis.service

[Service]
Type=simple
User=${SUDO_USER:-nexus}
WorkingDirectory=${NEXUS_HOME}
Environment="PYTHONPATH=${NEXUS_HOME}"
Environment="NEXUS_HOME=${NEXUS_HOME}"
Environment="NEXUS_GATE=${GATE_MODE}"
ExecStart=${VENV_DIR}/bin/python nexus.py --gate ${GATE_MODE} --node ${NODE_PROFILE}
Restart=on-failure
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
SYSTEMD

  systemctl daemon-reload
  systemctl enable smart-nexus-m2m.service 2>/dev/null || true
  ok "systemd service installed (smart-nexus-m2m.service)"
  info "Start with: sudo systemctl start smart-nexus-m2m"
elif $IS_UBUNTU; then
  # User-level service
  USER_SYSTEMD="${HOME}/.config/systemd/user"
  mkdir -p "${USER_SYSTEMD}"
  cat > "${USER_SYSTEMD}/smart-nexus-m2m.service" << SYSTEMD
[Unit]
Description=Smart Nexus M2M vSovereign
After=default.target

[Service]
Type=simple
WorkingDirectory=${NEXUS_HOME}
Environment="PYTHONPATH=${NEXUS_HOME}"
ExecStart=${VENV_DIR}/bin/python nexus.py --gate ${GATE_MODE}
Restart=on-failure
RestartSec=10

[Install]
WantedBy=default.target
SYSTEMD
  systemctl --user daemon-reload 2>/dev/null || true
  systemctl --user enable smart-nexus-m2m.service 2>/dev/null || true
  ok "User systemd service installed"
  info "Start with: systemctl --user start smart-nexus-m2m"
fi

hdr "═══ STEP 8: Termux Boot Script ═══"

if $IS_TERMUX; then
  BOOT_DIR="${HOME}/.termux/boot"
  mkdir -p "${BOOT_DIR}"
  cat > "${BOOT_DIR}/start-nexus.sh" << TERMUXBOOT
#!/data/data/com.termux/files/usr/bin/bash
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
# Smart Nexus M2M — Termux Boot Auto-Start
termux-wake-lock
cd "${NEXUS_HOME}"
source venv/bin/activate
python nexus.py --node termux --gate ${GATE_MODE} &>> logs/termux_boot.log &
TERMUXBOOT
  chmod +x "${BOOT_DIR}/start-nexus.sh"
  ok "Termux boot script created"
  info "Install Termux:Boot app to enable auto-start"
fi

hdr "═══ STEP 9: Launch Script ═══"

cat > "${NEXUS_HOME}/start.sh" << 'STARTSH'
#!/usr/bin/env bash
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ — Smart Nexus M2M Launcher
set -euo pipefail
NEXUS_HOME="$(cd "$(dirname "$0")" && pwd)"
VENV="${NEXUS_HOME}/venv/bin/python"
cd "${NEXUS_HOME}"
exec "${VENV}" nexus.py "$@"
STARTSH
chmod +x "${NEXUS_HOME}/start.sh"
ok "start.sh created"

# Write config with detected node profile
cat > "${NEXUS_HOME}/data/nexus_config_bootstrap.json" << CFGJSON
{
  "node_profile_detected": "${NODE_PROFILE}",
  "gate_mode": "${GATE_MODE}",
  "bootstrapped_at": "$(date -Iseconds)",
  "ollama_host": "http://localhost:11434"
}
CFGJSON
ok "Bootstrap config written"

hdr "═══ STEP 10: Verify Installation ═══"

ERRORS=0

command -v git &>/dev/null     && ok "git"       || { warn "git missing";   ((ERRORS++)); }
"${PYTHON}" -c "import textual" 2>/dev/null && ok "textual"   || { warn "textual not installed"; ((ERRORS++)); }
"${PYTHON}" -c "import rich"    2>/dev/null && ok "rich"       || { warn "rich not installed";    ((ERRORS++)); }
"${PYTHON}" -c "import aiohttp" 2>/dev/null && ok "aiohttp"    || { warn "aiohttp not installed"; ((ERRORS++)); }
[[ -f "${NEXUS_HOME}/nexus.py" ]] && ok "nexus.py present" || { err "nexus.py MISSING"; ((ERRORS++)); }
[[ -f "${NEXUS_HOME}/identity.py" ]] && ok "identity.py present" || { err "identity.py MISSING"; ((ERRORS++)); }

if $IS_UBUNTU && ! $SKIP_OLLAMA; then
  command -v ollama &>/dev/null && ok "ollama" || warn "ollama not in PATH"
fi

echo ""
if [[ $ERRORS -eq 0 ]]; then
  echo -e "${GREEN}${BOLD}  ✓ Smart Nexus M2M vSovereign successfully installed!${NC}"
else
  echo -e "${YELLOW}  ⚠ Installed with ${ERRORS} warning(s). Check above.${NC}"
fi

echo ""
echo -e "${CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${WHITE}  Launch Smart Nexus M2M:${NC}"
echo -e ""
echo -e "${YELLOW}    cd ${NEXUS_HOME}${NC}"
echo -e "${YELLOW}    ./start.sh${NC}"
echo -e ""
echo -e "${DIM}  Or with options:${NC}"
echo -e "${YELLOW}    ./start.sh --gate strict --node ${NODE_PROFILE}${NC}"
echo -e ""
if $IS_UBUNTU; then
  echo -e "${DIM}  As service:${NC}"
  echo -e "${YELLOW}    systemctl --user start smart-nexus-m2m${NC}"
  echo -e "${YELLOW}    journalctl --user -fu smart-nexus-m2m${NC}"
fi
echo -e "${CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e ""
echo -e "${YELLOW}  بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ${NC}"
echo -e "${WHITE}  لا إله إلا الله محمد رسول الله${NC}"
echo -e "${DIM}  وَالْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ${NC}"
echo ""
