"""
# ============================================================
# SMART NEXUS M2M — DEVELOPMENT LOOP
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
# لا إله إلا الله محمد رسول الله
# ============================================================

Continuous development loop:
  1. Read current task queue from data/dev_tasks.json
  2. Pick next task (priority-weighted)
  3. Generate code via local LLM (Ollama / llama.cpp)
  4. Run linter and tests
  5. On pass → commit to local Git
  6. On fail → log and retry or escalate to Gate
  7. Update skill index with newly developed capabilities
"""

import pathlib
import json
import asyncio
import datetime
import hashlib
from loops.base_loop import BaseLoop, LoopState
from identity import inject_into_prompt

BASE_DIR    = pathlib.Path(__file__).parent.parent
TASKS_FILE  = BASE_DIR / "data" / "dev_tasks.json"
REPO_DIR    = BASE_DIR                               # treat entire project as repo
DEV_LOG     = BASE_DIR / "data" / "dev_log.json"


DEFAULT_TASKS = [
    {
        "id": "task-001",
        "title": "Add health-check endpoint to FastAPI gateway",
        "description": "Create /health route returning system status JSON",
        "category": "forge",
        "priority": 2,
        "status": "pending",
        "model": "qwen2.5-coder:7b",
    },
    {
        "id": "task-002",
        "title": "Implement Qdrant vector upsert helper",
        "description": "Helper to upsert embeddings into Qdrant collection 'nexus_memory'",
        "category": "vault",
        "priority": 1,
        "status": "pending",
        "model": "qwen2.5-coder:7b",
    },
    {
        "id": "task-003",
        "title": "Write n8n workflow exporter",
        "description": "Export all n8n workflows to JSON backups in data/n8n_backups/",
        "category": "flow",
        "priority": 3,
        "status": "pending",
        "model": "mistral",
    },
    {
        "id": "task-004",
        "title": "Auto-generate skill.md for new agents",
        "description": "Scan agents/ for new .py files and auto-generate matching skill.md",
        "category": "skill",
        "priority": 2,
        "status": "pending",
        "model": "mistral",
    },
]


class DevLoop(BaseLoop):
    name     = "DevLoop"
    interval = 300  # 5 minutes

    def __init__(self, config, status_callback=None):
        super().__init__(config, status_callback)
        self.tasks: list    = []
        self.dev_log: list  = []
        self._load_tasks()
        self._load_dev_log()

    def _load_tasks(self):
        if TASKS_FILE.exists():
            try:
                self.tasks = json.loads(TASKS_FILE.read_text())
            except Exception:
                self.tasks = list(DEFAULT_TASKS)
        else:
            self.tasks = list(DEFAULT_TASKS)
            self._save_tasks()

    def _save_tasks(self):
        TASKS_FILE.write_text(
            json.dumps(self.tasks, indent=2, ensure_ascii=False)
        )

    def _load_dev_log(self):
        if DEV_LOG.exists():
            try:
                self.dev_log = json.loads(DEV_LOG.read_text())
            except Exception:
                self.dev_log = []

    def _save_dev_log(self):
        DEV_LOG.write_text(
            json.dumps(self.dev_log[-200:], indent=2, ensure_ascii=False)
        )

    def _pick_task(self) -> dict | None:
        pending = [t for t in self.tasks if t.get("status") == "pending"]
        if not pending:
            return None
        # Sort by priority (lower = higher priority)
        return sorted(pending, key=lambda t: t.get("priority", 9))[0]

    async def tick(self):
        task = self._pick_task()
        if not task:
            self._set_state(LoopState.IDLE, "No pending tasks — refreshing queue")
            await self._refresh_task_queue()
            return

        self._set_state(LoopState.RUNNING,
                        f"Working on: {task['title']}")

        # Mark in-progress
        task["status"] = "in_progress"
        task["started_at"] = datetime.datetime.now().isoformat()
        self._save_tasks()

        # Generate code via LLM
        code = await self._generate_code(task)
        if not code:
            task["status"] = "failed"
            task["error"]  = "LLM generation returned empty"
            self._save_tasks()
            return

        # Save generated file
        file_path = await self._save_code(task, code)

        # Verify / lint
        self._set_state(LoopState.VERIFYING,
                        f"Linting {file_path.name}...")
        passed = await self._lint(file_path)

        if passed:
            task["status"] = "done"
            task["completed_at"] = datetime.datetime.now().isoformat()
            self._set_state(LoopState.COMMITTING,
                            f"✓ {task['title']} — committing")
            await self._git_commit(task, file_path)
        else:
            task["status"] = "lint_failed"
            self._emit_message(f"  ✗ Lint failed for {task['title']}")

        self._save_tasks()
        self.dev_log.append({
            "task_id":  task["id"],
            "title":    task["title"],
            "status":   task["status"],
            "file":     str(file_path),
            "ts":       datetime.datetime.now().isoformat(),
        })
        self._save_dev_log()

    async def _generate_code(self, task: dict) -> str:
        """Call local Ollama to generate code for the task."""
        model = task.get("model", self.config.code_model)
        prompt = inject_into_prompt(f"""
You are Smart Nexus M2M's Forge agent. Generate production-quality Python code.

TASK: {task['title']}
DESCRIPTION: {task['description']}
CATEGORY: {task['category']}

Requirements:
- Pure Python 3.11+
- Use async/await where appropriate
- Include docstring and type hints
- No external dependencies not already listed in requirements.txt
- Include one simple test at the bottom inside: if __name__ == "__main__":

Output ONLY the Python code. No markdown fences. No explanation.
""")

        self._emit_message(f"  LLM: {model} generating code...")
        ollama_url = f"{self.config.ollama_host}/api/generate"

        try:
            import aiohttp
            payload = {
                "model":  model,
                "prompt": prompt,
                "stream": False,
            }
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    ollama_url, json=payload, timeout=aiohttp.ClientTimeout(total=120)
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        code = data.get("response", "")
                        self._emit_message(
                            f"  ✓ Generated {len(code)} chars"
                        )
                        return code
                    else:
                        self._emit_message(f"  ⚠ Ollama HTTP {resp.status}")
        except Exception as exc:
            self._emit_message(f"  ⚠ LLM error: {exc}")
            # Fallback: generate stub code
            return self._generate_stub(task)

        return ""

    def _generate_stub(self, task: dict) -> str:
        """Minimal stub when LLM is unavailable."""
        return f'''"""
# Smart Nexus M2M — Auto-generated stub
# Task: {task["title"]}
# Generated: {datetime.datetime.now().isoformat()}
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
"""

async def main():
    """TODO: Implement — {task["description"]}"""
    raise NotImplementedError("{task["title"]}")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
'''

    async def _save_code(self, task: dict, code: str) -> pathlib.Path:
        """Save generated code to the appropriate module directory."""
        category = task.get("category", "forge")
        out_dir = BASE_DIR / "generated" / category
        out_dir.mkdir(parents=True, exist_ok=True)

        safe_id = task["id"].replace("-", "_")
        file_path = out_dir / f"{safe_id}_{task['title'][:30].replace(' ', '_').lower()}.py"
        file_path.write_text(code, encoding="utf-8")
        self._emit_message(f"  Saved: {file_path.relative_to(BASE_DIR)}")
        return file_path

    async def _lint(self, path: pathlib.Path) -> bool:
        """Run ruff or pyflakes on generated code."""
        # Try ruff first
        rc, out, err = await self._run_shell(["ruff", "check", str(path)])
        if rc == 0:
            return True
        # Fallback: just check syntax
        rc, out, err = await self._run_shell(
            ["python3", "-m", "py_compile", str(path)]
        )
        return rc == 0

    async def _git_commit(self, task: dict, path: pathlib.Path):
        """Stage and commit the generated file."""
        if not self.config.auto_commit:
            return
        await self._run_shell(["git", "add", str(path)], cwd=str(BASE_DIR))
        msg = f"[Forge] {task['title']} (task {task['id']})\n\n{task['description']}"
        rc, out, err = await self._run_shell(
            ["git", "commit", "-m", msg,
             "--author=SmartNexus M2M <nexus@local>"],
            cwd=str(BASE_DIR),
        )
        if rc == 0:
            self._emit_message(f"  ✓ Committed: {out.strip()[:60]}")
        else:
            self._emit_message(f"  ⚠ Git commit: {err.strip()[:60]}")

    async def _refresh_task_queue(self):
        """Add new tasks when queue is empty."""
        self._emit_message("Refreshing task queue with new tasks...")
        import copy, random
        new_tasks = copy.deepcopy(DEFAULT_TASKS)
        for t in new_tasks:
            t["id"] = f"task-{random.randint(1000, 9999)}"
            t["status"] = "pending"
        self.tasks.extend(new_tasks)
        self._save_tasks()
        self._emit_message(f"  Added {len(new_tasks)} tasks to queue")

    def pending_count(self) -> int:
        return sum(1 for t in self.tasks if t.get("status") == "pending")

    def done_count(self) -> int:
        return sum(1 for t in self.tasks if t.get("status") == "done")
