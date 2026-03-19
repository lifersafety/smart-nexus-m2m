"""
# ============================================================
# SMART NEXUS M2M — BASE LOOP ENGINE
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
# لا إله إلا الله محمد رسول الله
# ============================================================
"""

import asyncio
import datetime
from enum import Enum
from typing import Callable, Optional
from nexus_logger import get_logger


class LoopState(str, Enum):
    IDLE      = "IDLE"
    RUNNING   = "RUNNING"
    VERIFYING = "VERIFYING"
    COMMITTING= "COMMITTING"
    WAITING   = "WAITING"
    ERROR     = "ERROR"
    PAUSED    = "PAUSED"
    EVOLVING  = "EVOLVING"


class BaseLoop:
    """
    Abstract base for all Smart Nexus M2M continuous loops.

    Each loop:
      1. Runs tick() every `interval` seconds
      2. Reports state changes to the TUI via status_callback
      3. Logs every action via nexus_logger
      4. Respects pause/resume/stop signals
    """

    name: str     = "BaseLoop"
    interval: int = 300  # seconds between ticks

    def __init__(self, config, status_callback: Optional[Callable] = None):
        self.config          = config
        self.status_callback = status_callback  # (loop_name, state, message) → None
        self.state           = LoopState.IDLE
        self.last_run        = None
        self.run_count       = 0
        self.error_count     = 0
        self.last_error      = None
        self.messages        = []          # ring buffer of last 100 messages
        self._stop_event     = asyncio.Event()
        self._pause_event    = asyncio.Event()
        self._pause_event.set()            # not paused by default
        self.log             = get_logger(self.name)
        self.log.info(f"{self.name} initialized")

    # ── Lifecycle ──────────────────────────────────────────────

    async def start(self):
        """Run the loop forever until stopped."""
        self._set_state(LoopState.IDLE, "Loop started, waiting for first tick")
        while not self._stop_event.is_set():
            # Respect pause
            await self._pause_event.wait()
            if self._stop_event.is_set():
                break

            self._set_state(LoopState.RUNNING, f"Tick #{self.run_count + 1}")
            try:
                await self.tick()
                self.run_count  += 1
                self.last_run    = datetime.datetime.now()
                self._set_state(LoopState.WAITING,
                                f"✓ Tick done. Next in {self.interval}s")
            except asyncio.CancelledError:
                break
            except Exception as exc:
                self.error_count += 1
                self.last_error   = str(exc)
                self._set_state(LoopState.ERROR, f"ERROR: {exc}")
                self.log.exception(f"Error in {self.name}.tick()")
                await asyncio.sleep(min(60, self.interval))
                continue

            # Wait for next interval (interruptible)
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(), timeout=self.interval
                )
            except asyncio.TimeoutError:
                pass

        self._set_state(LoopState.IDLE, "Loop stopped")

    def stop(self):
        self._stop_event.set()

    def pause(self):
        self._pause_event.clear()
        self._set_state(LoopState.PAUSED, "Paused")

    def resume(self):
        self._pause_event.set()
        self._set_state(LoopState.IDLE, "Resumed")

    def force_tick(self):
        """Signal the loop to run its next tick immediately."""
        # The waiting is done via asyncio.wait_for — we just stop the wait
        self._stop_event.set()
        self._stop_event.clear()

    # ── Subclasses must implement ──────────────────────────────

    async def tick(self):
        """One unit of work. Override in subclasses."""
        raise NotImplementedError

    # ── Helpers ───────────────────────────────────────────────

    def _set_state(self, state: LoopState, message: str = ""):
        self.state = state
        self.log.debug(f"[{state}] {message}")
        self._emit_message(message)
        if self.status_callback:
            try:
                self.status_callback(self.name, state, message)
            except Exception:
                pass

    def _emit_message(self, msg: str):
        ts  = datetime.datetime.now().strftime("%H:%M:%S")
        entry = f"[{ts}] [{self.name}] {msg}"
        self.messages.append(entry)
        if len(self.messages) > 200:
            self.messages = self.messages[-100:]

    def status_dict(self) -> dict:
        return {
            "name":        self.name,
            "state":       self.state.value,
            "run_count":   self.run_count,
            "error_count": self.error_count,
            "last_run":    self.last_run.isoformat() if self.last_run else "never",
            "last_error":  self.last_error or "none",
        }

    async def _run_shell(self, cmd: list, cwd: str = None) -> tuple[int, str, str]:
        """Run a shell command asynchronously and return (rc, stdout, stderr)."""
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=cwd,
        )
        stdout, stderr = await proc.communicate()
        return proc.returncode, stdout.decode(errors="replace"), stderr.decode(errors="replace")
