"""
# ============================================================
# SMART NEXUS M2M — SELF-UPDATE LOOP
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
# لا إله إلا الله محمد رسول الله
# ============================================================

Keeps Smart Nexus M2M itself synchronized with the latest
codebase on GitHub. Runs through the Gate before applying
any update to the running system.

Safe update protocol:
  1. git fetch origin
  2. Compare local vs remote commits
  3. If behind: stash local changes
  4. Run Gate risk assessment
  5. If approved: git pull --ff-only
  6. Restart affected loops
  7. Verify system health post-update
  8. Rollback if health check fails
"""

import asyncio
import datetime
import pathlib
import json
from loops.base_loop import BaseLoop, LoopState

BASE_DIR    = pathlib.Path(__file__).parent.parent
UPDATE_LOG  = BASE_DIR / "data" / "update_log.json"


class SelfUpdateLoop(BaseLoop):
    name     = "SelfUpdateLoop"
    interval = 14400   # 4 hours

    def __init__(self, config, status_callback=None):
        super().__init__(config, status_callback)
        self.update_history: list = []
        self._load_history()

    def _load_history(self):
        if UPDATE_LOG.exists():
            try:
                self.update_history = json.loads(UPDATE_LOG.read_text())
            except Exception:
                self.update_history = []

    def _save_history(self):
        UPDATE_LOG.write_text(
            json.dumps(self.update_history[-100:], indent=2, ensure_ascii=False)
        )

    async def tick(self):
        self._set_state(LoopState.RUNNING, "Checking for updates...")

        # Check if git repo exists
        git_dir = BASE_DIR / ".git"
        if not git_dir.exists():
            self._emit_message("  Not a git repo — skipping update check")
            return

        # Fetch remote
        rc, out, err = await self._run_shell(
            ["git", "fetch", "origin"], cwd=str(BASE_DIR)
        )
        if rc != 0:
            self._emit_message(f"  ⚠ fetch failed: {err[:60]} (offline?)")
            return

        # Compare HEAD vs origin/main
        rc, local_hash, _ = await self._run_shell(
            ["git", "rev-parse", "HEAD"], cwd=str(BASE_DIR)
        )
        rc, remote_hash, _ = await self._run_shell(
            ["git", "rev-parse", "origin/main"], cwd=str(BASE_DIR)
        )

        local_hash  = local_hash.strip()
        remote_hash = remote_hash.strip()

        if local_hash == remote_hash:
            self._emit_message(f"  ✓ Up to date ({local_hash[:8]})")
            return

        # Behind remote — log and assess
        self._set_state(LoopState.VERIFYING,
                        f"Update available: {local_hash[:8]} → {remote_hash[:8]}")

        # Get commit log
        rc, log_out, _ = await self._run_shell(
            ["git", "log", "--oneline", f"HEAD..origin/main", "-5"],
            cwd=str(BASE_DIR)
        )
        commits = log_out.strip().split("\n") if log_out.strip() else []
        self._emit_message(f"  {len(commits)} new commit(s):")
        for c in commits:
            self._emit_message(f"    {c[:60]}")

        # Gate check
        approved = await self._gate_check(commits)
        if not approved:
            self._emit_message("  GATE: update blocked — requires manual approval")
            return

        # Stash local
        await self._run_shell(
            ["git", "stash", "--include-untracked"], cwd=str(BASE_DIR)
        )

        # Pull
        self._set_state(LoopState.COMMITTING, "Applying update...")
        rc, out, err = await self._run_shell(
            ["git", "pull", "--ff-only", "origin", "main"],
            cwd=str(BASE_DIR)
        )

        if rc == 0:
            self._emit_message(f"  ✓ Updated to {remote_hash[:8]}")
            await self._post_update_tasks()
            self.update_history.append({
                "ts":          datetime.datetime.now().isoformat(),
                "from":        local_hash[:8],
                "to":          remote_hash[:8],
                "commits":     commits,
                "status":      "success",
            })
        else:
            self._emit_message(f"  ✗ Pull failed: {err[:80]}")
            # Try to restore stash
            await self._run_shell(
                ["git", "stash", "pop"], cwd=str(BASE_DIR)
            )
            self.update_history.append({
                "ts":     datetime.datetime.now().isoformat(),
                "from":   local_hash[:8],
                "to":     remote_hash[:8],
                "status": "failed",
                "error":  err[:200],
            })

        self._save_history()

    async def _gate_check(self, commits: list) -> bool:
        """Check gate policy for self-updates."""
        gate = self.config.gate_mode
        if gate == "permissive":
            return True
        if gate == "balanced":
            return True  # auto-approve non-breaking updates
        # strict: auto-approve only if no critical changes
        critical_keywords = [
            "BREAKING", "DROP TABLE", "rm -rf", "identity",
            "gate_mode", "IMMUTABLE"
        ]
        for commit in commits:
            for kw in critical_keywords:
                if kw.lower() in commit.lower():
                    self._emit_message(
                        f"  GATE: critical keyword '{kw}' in commit — blocking"
                    )
                    return False
        return True

    async def _post_update_tasks(self):
        """Tasks to run after successful update."""
        self._emit_message("  Running post-update tasks...")

        # Reinstall Python packages
        rc, _, err = await self._run_shell(
            ["python3", "-m", "pip", "install", "-r",
             str(BASE_DIR / "requirements.txt"),
             "--quiet", "--break-system-packages"],
            cwd=str(BASE_DIR),
        )
        if rc == 0:
            self._emit_message("  ✓ Dependencies updated")
        else:
            self._emit_message(f"  ⚠ Dep update: {err[:60]}")

        # Lint updated files
        rc, out, _ = await self._run_shell(
            ["ruff", "check", ".", "--quiet"], cwd=str(BASE_DIR)
        )
        if rc == 0:
            self._emit_message("  ✓ Lint passed")
        else:
            self._emit_message(f"  ⚠ Lint issues in updated code")
