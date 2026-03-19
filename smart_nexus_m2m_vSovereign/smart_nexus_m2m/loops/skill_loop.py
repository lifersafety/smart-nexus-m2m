"""
# ============================================================
# SMART NEXUS M2M — SKILL LOOP
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
# لا إله إلا الله محمد رسول الله
# ============================================================

Continuously scans the skills/ directory for .md files,
parses them, extracts capabilities, and keeps the agent
knowledge base synchronized. Also pulls new skill files
from the configured GitHub repo.
"""

import pathlib
import hashlib
import json
import datetime
import asyncio
from loops.base_loop import BaseLoop, LoopState

SKILLS_DIR = pathlib.Path(__file__).parent.parent / "skills"
SKILLS_INDEX = pathlib.Path(__file__).parent.parent / "data" / "skills_index.json"


class SkillLoop(BaseLoop):
    name     = "SkillLoop"
    interval = 600  # 10 minutes

    def __init__(self, config, status_callback=None):
        super().__init__(config, status_callback)
        self.skills: dict = {}   # name → {hash, capabilities, path, loaded_at}
        self._load_index()

    def _load_index(self):
        if SKILLS_INDEX.exists():
            try:
                self.skills = json.loads(SKILLS_INDEX.read_text())
            except Exception:
                self.skills = {}

    def _save_index(self):
        SKILLS_INDEX.write_text(
            json.dumps(self.skills, indent=2, ensure_ascii=False)
        )

    async def tick(self):
        self._set_state(LoopState.RUNNING, "Scanning skills/ directory...")
        SKILLS_DIR.mkdir(parents=True, exist_ok=True)

        md_files = list(SKILLS_DIR.glob("**/*.md"))
        self._emit_message(f"Found {len(md_files)} skill files")

        updated = 0
        for md_path in md_files:
            await self._process_skill(md_path)
            updated += 1
            await asyncio.sleep(0)  # yield

        # Try to pull new skills from GitHub
        await self._pull_remote_skills()

        self._save_index()
        self._set_state(
            LoopState.COMMITTING,
            f"Indexed {updated} skills. Total: {len(self.skills)}"
        )
        await asyncio.sleep(1)
        self.log.info(f"SkillLoop: {len(self.skills)} skills in index")

    async def _process_skill(self, path: pathlib.Path):
        """Parse a skill .md file and extract metadata."""
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
            file_hash = hashlib.sha256(content.encode()).hexdigest()[:16]
            skill_name = path.stem

            if self.skills.get(skill_name, {}).get("hash") == file_hash:
                return  # unchanged

            # Extract capabilities from markdown headers + bullet points
            capabilities = []
            for line in content.splitlines():
                line = line.strip()
                if line.startswith("## ") or line.startswith("### "):
                    capabilities.append(line.lstrip("#").strip())
                elif line.startswith("- ") and len(line) > 3:
                    capabilities.append(line[2:].strip())

            self.skills[skill_name] = {
                "hash":         file_hash,
                "path":         str(path.relative_to(SKILLS_DIR.parent)),
                "capabilities": capabilities[:30],  # cap at 30
                "loaded_at":    datetime.datetime.now().isoformat(),
                "size_bytes":   len(content),
            }
            self._emit_message(
                f"  ✓ Loaded skill: {skill_name} "
                f"({len(capabilities)} capabilities)"
            )
        except Exception as exc:
            self.log.warning(f"Failed to parse {path}: {exc}")

    async def _pull_remote_skills(self):
        """Pull skill updates from the configured GitHub repo."""
        repo = getattr(self.config, "skills_repo", "")
        if not repo:
            return
        self._emit_message(f"Pulling skills from {repo}...")
        rc, out, err = await self._run_shell(
            ["git", "-C", str(SKILLS_DIR), "pull", "--ff-only"],
        )
        if rc == 0:
            self._emit_message(f"  ✓ Skills repo updated: {out.strip()[:80]}")
        else:
            self._emit_message(f"  ⚠ Skills pull: {err.strip()[:80]}")

    def get_all_capabilities(self) -> list[str]:
        """Flatten all capabilities across all skills."""
        caps = []
        for skill in self.skills.values():
            caps.extend(skill.get("capabilities", []))
        return list(set(caps))

    def get_skill_context(self) -> str:
        """Return a formatted skill context string for injection into prompts."""
        lines = ["## Available Skills & Capabilities\n"]
        for name, meta in self.skills.items():
            caps = meta.get("capabilities", [])[:5]
            lines.append(f"### {name}")
            for c in caps:
                lines.append(f"  - {c}")
        return "\n".join(lines)
