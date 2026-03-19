#!/usr/bin/env bash
# ============================================================
# SMART NEXUS M2M — CONTINUOUS SELF-UPDATE SCRIPT
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
# لا إله إلا الله محمد رسول الله
# ============================================================
# Runs as a cron job or daemon. Checks for:
#   1. Upstream git updates (if remote configured)
#   2. New skill .md files added to skills/
#   3. New prompt .yaml files added to prompts/
#   4. Python package upgrades for core dependencies
#   5. Ollama model updates
# On changes: git pull → pip upgrade → restart service
# ============================================================
set -uo pipefail

NEXUS_HOME="${NEXUS_HOME:-${HOME}/smart_nexus_m2m}"
VENV_PY="${NEXUS_HOME}/venv/bin/python"
VENV_PIP="${NEXUS_HOME}/venv/bin/pip"
LOG_FILE="${NEXUS_HOME}/logs/self_update.log"
LOCK_FILE="/tmp/nexus_update.lock"

GREEN='\033[0;32m'  YELLOW='\033[1;33m'  RED='\033[0;31m'
CYAN='\033[0;36m'   DIM='\033[0;90m'     NC='\033[0m'

log() { echo -e "$(date '+%Y-%m-%dT%H:%M:%S') $*" | tee -a "${LOG_FILE}"; }
ok()  { log "${GREEN}  ✓ $*${NC}"; }
warn(){ log "${YELLOW}  ⚠ $*${NC}"; }
err() { log "${RED}  ✗ $*${NC}"; }
info(){ log "${CYAN}  → $*${NC}"; }

# ── Lock guard ────────────────────────────────────────────────
if [[ -f "${LOCK_FILE}" ]]; then
  PID=$(cat "${LOCK_FILE}" 2>/dev/null || echo "?")
  if kill -0 "$PID" 2>/dev/null; then
    warn "Update already running (PID=${PID}). Skipping."
    exit 0
  fi
fi
echo $$ > "${LOCK_FILE}"
trap 'rm -f "${LOCK_FILE}"' EXIT

mkdir -p "${NEXUS_HOME}/logs"
log "═══ Smart Nexus M2M Self-Update ═══"

cd "${NEXUS_HOME}"

CHANGED=false

# ── 1. Git pull ───────────────────────────────────────────────
if git remote -v 2>/dev/null | grep -q origin; then
  info "Checking upstream git..."
  BEFORE=$(git rev-parse HEAD 2>/dev/null || echo "none")
  git fetch origin --quiet 2>/dev/null || warn "git fetch failed"
  AFTER=$(git rev-parse origin/main 2>/dev/null || \
          git rev-parse origin/master 2>/dev/null || echo "none")
  if [[ "${BEFORE}" != "${AFTER}" && "${AFTER}" != "none" ]]; then
    info "New commits found. Pulling..."
    git pull --ff-only origin main 2>/dev/null || \
    git pull --ff-only origin master 2>/dev/null || warn "git pull failed"
    ok "Git updated: ${BEFORE:0:8} → ${AFTER:0:8}"
    CHANGED=true
  else
    ok "Git up to date (${BEFORE:0:8})"
  fi
else
  info "No remote configured. Skipping git pull."
fi

# ── 2. New skill files ────────────────────────────────────────
SKILL_COUNT=$(find "${NEXUS_HOME}/skills" -name "*.md" 2>/dev/null | wc -l)
info "Skills: ${SKILL_COUNT} .md files found"

# ── 3. New prompt files ───────────────────────────────────────
PROMPT_COUNT=$(find "${NEXUS_HOME}/prompts" -name "*.yaml" 2>/dev/null | wc -l)
info "Prompts: ${PROMPT_COUNT} .yaml files found"

# ── 4. Python package upgrades ────────────────────────────────
info "Checking core package versions..."
CORE_PACKAGES="textual rich aiohttp pydantic langchain langgraph"
for pkg in $CORE_PACKAGES; do
  CURRENT=$(${VENV_PY} -m pip show "$pkg" 2>/dev/null | grep Version | awk '{print $2}' || echo "?")
  LATEST=$(${VENV_PIP} install "${pkg}==" 2>&1 | grep -oP '(?<=from versions: ).*' | tr ',' '\n' | tail -1 | tr -d ' ' || echo "?")
  if [[ "${CURRENT}" != "?" && "${LATEST}" != "?" && "${CURRENT}" != "${LATEST}" ]]; then
    info "Upgrade available: ${pkg} ${CURRENT} → ${LATEST}"
    ${VENV_PIP} install --quiet --upgrade "$pkg" && ok "Upgraded ${pkg}" || warn "Failed to upgrade ${pkg}"
    CHANGED=true
  fi
done

# ── 5. Ollama model updates ────────────────────────────────────
if command -v ollama &>/dev/null; then
  info "Checking Ollama models..."
  MODELS=$(ollama list 2>/dev/null | tail -n +2 | awk '{print $1}' || echo "")
  for model in $MODELS; do
    # Just re-pull to check for updates (ollama pull is idempotent)
    ollama pull "$model" --quiet 2>/dev/null && ok "Model up to date: $model" || warn "Model pull failed: $model"
  done
fi

# ── 6. Restart service if changed ─────────────────────────────
if $CHANGED; then
  info "Changes detected — restarting Smart Nexus M2M service..."

  # Try systemd user service
  if systemctl --user is-active smart-nexus-m2m.service &>/dev/null; then
    systemctl --user restart smart-nexus-m2m.service && ok "Service restarted" || warn "Service restart failed"
  # Try system service
  elif systemctl is-active smart-nexus-m2m.service &>/dev/null 2>&1; then
    sudo systemctl restart smart-nexus-m2m.service && ok "System service restarted" || warn "System service restart failed"
  else
    warn "No running service found — skipping restart"
  fi
else
  ok "No changes. Service not restarted."
fi

log "═══ Self-Update Complete ═══"
log ""
