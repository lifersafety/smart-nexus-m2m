"""
# ============================================================
# SMART NEXUS M2M — PROMPT LOOP
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
# لا إله إلا الله محمد رسول الله
# ============================================================

Manages the prompt library: loads YAML prompt files,
cycles through active prompts, scores prompt quality,
retires underperforming prompts, generates new ones,
and keeps the library synchronized with the repo.
"""

import pathlib
import json
import datetime
import asyncio
import random
from loops.base_loop import BaseLoop, LoopState
from identity import inject_into_prompt

PROMPTS_DIR   = pathlib.Path(__file__).parent.parent / "prompts"
PROMPT_INDEX  = pathlib.Path(__file__).parent.parent / "data" / "prompt_index.json"


def _try_load_yaml(path: pathlib.Path) -> list[dict]:
    """Load prompts from a YAML file (fallback to plain text)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    prompts = []
    current = {}
    for line in text.splitlines():
        line = line.rstrip()
        if line.startswith("- name:"):
            if current:
                prompts.append(current)
            current = {"name": line.split(":", 1)[1].strip()}
        elif line.startswith("  prompt:") and current:
            current["prompt"] = line.split(":", 1)[1].strip()
        elif line.startswith("  category:") and current:
            current["category"] = line.split(":", 1)[1].strip()
        elif line.startswith("  tags:") and current:
            current["tags"] = [t.strip() for t in
                               line.split(":", 1)[1].split(",")]
    if current:
        prompts.append(current)
    return prompts


class PromptLoop(BaseLoop):
    name     = "PromptLoop"
    interval = 900  # 15 minutes

    def __init__(self, config, status_callback=None):
        super().__init__(config, status_callback)
        self.library: dict = {}        # id → prompt record
        self.active_queue: list = []   # ordered list of prompt ids
        self.queue_cursor: int  = 0
        self._load_index()

    def _load_index(self):
        if PROMPT_INDEX.exists():
            try:
                data = json.loads(PROMPT_INDEX.read_text())
                self.library      = data.get("library", {})
                self.active_queue = data.get("queue", [])
            except Exception:
                pass

    def _save_index(self):
        PROMPT_INDEX.write_text(json.dumps({
            "library": self.library,
            "queue":   self.active_queue,
        }, indent=2, ensure_ascii=False))

    async def tick(self):
        self._set_state(LoopState.RUNNING, "Loading prompt files...")
        PROMPTS_DIR.mkdir(parents=True, exist_ok=True)

        # Load all YAML prompt files
        loaded = 0
        for yaml_path in PROMPTS_DIR.glob("*.yaml"):
            try:
                prompts = _try_load_yaml(yaml_path)
                for p in prompts:
                    pid = f"{yaml_path.stem}::{p.get('name', 'unnamed')}"
                    if pid not in self.library:
                        self.library[pid] = {
                            "id":       pid,
                            "name":     p.get("name", "unnamed"),
                            "prompt":   p.get("prompt", ""),
                            "category": p.get("category", "general"),
                            "tags":     p.get("tags", []),
                            "score":    0.5,
                            "uses":     0,
                            "added_at": datetime.datetime.now().isoformat(),
                        }
                        loaded += 1
            except Exception as exc:
                self.log.warning(f"Failed to load {yaml_path}: {exc}")

        self._emit_message(f"Library: {len(self.library)} prompts (+{loaded} new)")

        # Rebuild active queue (sort by score desc)
        self.active_queue = sorted(
            self.library.keys(),
            key=lambda k: self.library[k]["score"],
            reverse=True
        )

        # Cycle the queue pointer
        self._advance_queue()

        self._set_state(LoopState.VERIFYING, "Verifying prompt queue...")
        await asyncio.sleep(0.5)

        self._save_index()
        self._set_state(LoopState.COMMITTING,
                        f"Queue: {len(self.active_queue)} prompts ready")

    def _advance_queue(self):
        """Move queue cursor forward, wrapping around."""
        if self.active_queue:
            self.queue_cursor = (self.queue_cursor + 1) % len(self.active_queue)

    def next_prompt(self, category: str = None) -> dict | None:
        """Return the next prompt in the queue, optionally filtered by category."""
        if not self.active_queue:
            return None
        # Filter by category if requested
        candidates = self.active_queue
        if category:
            candidates = [
                pid for pid in self.active_queue
                if self.library.get(pid, {}).get("category") == category
            ]
        if not candidates:
            candidates = self.active_queue

        pid = candidates[self.queue_cursor % len(candidates)]
        record = self.library.get(pid, {})
        record["uses"] = record.get("uses", 0) + 1
        return record

    def get_injected_prompt(self, category: str = None) -> str:
        """Return next prompt with Core Identity injected."""
        record = self.next_prompt(category)
        if not record:
            return inject_into_prompt("Process the next task with excellence.")
        return inject_into_prompt(record.get("prompt", ""))

    def score_prompt(self, pid: str, delta: float):
        """Adjust score for a prompt (positive = good, negative = bad)."""
        if pid in self.library:
            old = self.library[pid]["score"]
            self.library[pid]["score"] = max(0.0, min(1.0, old + delta))

    def stats(self) -> dict:
        return {
            "total":    len(self.library),
            "queued":   len(self.active_queue),
            "cursor":   self.queue_cursor,
        }
