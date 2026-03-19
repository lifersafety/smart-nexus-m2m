#!/usr/bin/env bash
# ============================================================
# SMART NEXUS M2M — CRON SETUP
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
# لا إله إلا الله محمد رسول الله
# ============================================================
# Installs cron jobs for:
#   - self_update.sh   every 2 hours
#   - skill scan       every 30 min (via python direct)
#   - log rotation     daily at 00:05
# ============================================================
set -euo pipefail

NEXUS_HOME="${NEXUS_HOME:-${HOME}/smart_nexus_m2m}"
VENV_PY="${NEXUS_HOME}/venv/bin/python"
LOG_DIR="${NEXUS_HOME}/logs"

GREEN='\033[0;32m' YELLOW='\033[1;33m' CYAN='\033[0;36m' NC='\033[0m'
ok()  { echo -e "${GREEN}  ✓ $*${NC}"; }
info(){ echo -e "${CYAN}  → $*${NC}"; }

chmod +x "${NEXUS_HOME}/self_update.sh"
chmod +x "${NEXUS_HOME}/install.sh"

# ── Ubuntu cron ───────────────────────────────────────────────
if command -v crontab &>/dev/null; then
  info "Installing cron jobs..."

  # Get current crontab (ignore errors if empty)
  CURRENT_CRON=$(crontab -l 2>/dev/null || echo "")

  # Define jobs
  JOBS=(
    "0 */2 * * * NEXUS_HOME=${NEXUS_HOME} bash ${NEXUS_HOME}/self_update.sh >> ${LOG_DIR}/cron_update.log 2>&1"
    "5 0 * * * find ${LOG_DIR} -name '*.log' -mtime +7 -delete >> /dev/null 2>&1"
    "*/30 * * * * ${VENV_PY} -c \"import sys; sys.path.insert(0,'${NEXUS_HOME}'); from loops.skill_loop import SkillLoop; import asyncio; cfg=__import__('config').load_config(); sl=SkillLoop(cfg); asyncio.run(sl.tick())\" >> ${LOG_DIR}/cron_skills.log 2>&1"
  )

  NEW_CRON="${CURRENT_CRON}"
  ADDED=0
  for job in "${JOBS[@]}"; do
    MARKER=$(echo "$job" | awk '{print $6}')  # script name as marker
    if ! echo "${CURRENT_CRON}" | grep -qF "${MARKER}"; then
      NEW_CRON="${NEW_CRON}"$'\n'"${job}"
      ((ADDED++))
    else
      ok "Job already exists: ${MARKER}"
    fi
  done

  if [[ $ADDED -gt 0 ]]; then
    echo "${NEW_CRON}" | crontab -
    ok "Added ${ADDED} cron jobs"
  fi

  ok "Cron configuration complete"
  crontab -l

# ── Termux cron ───────────────────────────────────────────────
elif [[ -d /data/data/com.termux ]]; then
  info "Termux detected — setting up crond..."
  # Termux uses cronie
  pkg install -y cronie 2>/dev/null || true

  CRON_FILE="${HOME}/.crond_tabs/nexus"
  mkdir -p "${HOME}/.crond_tabs"
  cat > "${CRON_FILE}" << TERMUXCRON
NEXUS_HOME=${NEXUS_HOME}
0 */2 * * * bash ${NEXUS_HOME}/self_update.sh >> ${LOG_DIR}/cron_update.log 2>&1
5 0 * * * find ${LOG_DIR} -name '*.log' -mtime +7 -delete
TERMUXCRON
  ok "Termux cron file written to ${CRON_FILE}"
  info "Start crond with: crond -b -c ~/.crond_tabs"
fi

echo ""
echo -e "${GREEN}  Cron setup complete. Smart Nexus M2M will self-update every 2 hours.${NC}"
