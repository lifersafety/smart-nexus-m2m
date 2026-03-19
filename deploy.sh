#!/usr/bin/env bash
set -euo pipefail

# -------------------------------------------------------------------
# SMART NEXUS M2M – LOCAL DEPLOYMENT (no /opt)
# -------------------------------------------------------------------
# Run this script from the directory that contains all the Nexus files.
# It will set up Git, push to GitHub, and run bootstrap.sh in-place.
# -------------------------------------------------------------------

# --- Configuration (edit these if needed) ---------------------------------
GITHUB_USER="lifersafety"
GITHUB_REPO="smart-nexus-m2m"          # must match the name you created on GitHub
GIT_EMAIL="lifersafety@outlook.com"
GIT_NAME="lifersafety"
GATE_MODE="strict"                      # strict | balanced | permissive
# -------------------------------------------------------------------------

# Colors
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; CYAN='\033[0;36m'; NC='\033[0m'
info()  { echo -e "${CYAN}[INFO]${NC} $*"; }
ok()    { echo -e "${GREEN}[OK]${NC} $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $*"; }
err()   { echo -e "${RED}[ERROR]${NC} $*" >&2; exit 1; }

# --- Use the current directory as NEXUS_HOME -----------------------------
export NEXUS_HOME="$(pwd)"
info "NEXUS_HOME set to: $NEXUS_HOME"

# --- Set Git global identity ---------------------------------------------
git config --global user.name "$GIT_NAME"  2>/dev/null || true
git config --global user.email "$GIT_EMAIL" 2>/dev/null || true
ok "Global Git identity set to $GIT_NAME <$GIT_EMAIL>"

# --- Initialize Git repository if not already ---------------------------
if [[ ! -d .git ]]; then
    info "Initializing Git repository in $NEXUS_HOME"
    git init
    git add .
    git commit -m "Initial Smart Nexus M2M vSovereign

بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
لا إله إلا الله محمد رسول الله"
    ok "Initial commit created"
else
    info "Git repository already exists"
fi

# --- Add remote if missing ------------------------------------------------
if ! git remote | grep -q origin; then
    REPO_URL="https://github.com/${GITHUB_USER}/${GITHUB_REPO}.git"
    info "Adding remote origin: $REPO_URL"
    git remote add origin "$REPO_URL"
else
    info "Remote 'origin' already exists"
fi

# --- Push to GitHub -------------------------------------------------------
info "Pushing to GitHub (you may be prompted for credentials)"
git branch -M main
if git push -u origin main; then
    ok "Push successful"
else
    warn "Push failed. Please ensure:"
    warn "  1. The repository '${GITHUB_USER}/${GITHUB_REPO}' exists on GitHub"
    warn "  2. You have write access (use a personal access token if 2FA is enabled)"
    warn "  3. Run the push manually after fixing: git push -u origin main"
fi

# --- Make bootstrap executable --------------------------------------------
chmod +x bootstrap.sh

# --- Run bootstrap with the correct profile ------------------------------
info "Running bootstrap with profile=surface, gate=$GATE_MODE"
./bootstrap.sh --profile surface --gate "$GATE_MODE"

ok "All steps completed!"
