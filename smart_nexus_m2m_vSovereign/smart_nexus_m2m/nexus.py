"""
# ============================================================
# SMART NEXUS M2M — TEXTUAL TUI COMMAND CENTER
# أَعُوذُ بِاللَّهِ مِنَ الشَّيْطَانِ الرَّجِيمِ
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
# لا إله إلا الله محمد رسول الله
# وَالْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ
# ============================================================

Smart Nexus M2M vSovereign — Textual TUI Command Center
Build. Route. Verify. Evolve. Never Break.

Targets:
  • Ubuntu Server 24.04 LTS (Surface Pro 5, HP EliteDesk G7)
  • Termux (Android — Samsung Galaxy Z Fold 2)

Usage:
  python3 nexus.py
  python3 nexus.py --node surface     # Force node profile
  python3 nexus.py --gate permissive  # Override gate mode
  python3 nexus.py --no-install       # Skip installer loop
"""

from __future__ import annotations

import asyncio
import sys
import argparse
import datetime
import pathlib
import json
from typing import Optional

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical, ScrollableContainer
from textual.reactive import reactive
from textual.screen import Screen, ModalScreen
from textual.widgets import (
    Header, Footer, Static, Label, Button, RichLog,
    ProgressBar, DataTable, TabbedContent, TabPane,
    Input, Markdown
)
from textual.worker import Worker, get_current_worker
from textual import on, work
from rich.text import Text
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress
from rich import box

# ── Local imports ─────────────────────────────────────────────
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from identity import (
    CORE_IDENTITY_BLOCK, SYSTEM_NAME, SYSTEM_VERSION,
    SYSTEM_SLOGAN, get_identity_block
)
from config import load_config, save_config, NexusConfig
from nexus_logger import get_logger, audit
from loops.base_loop import LoopState
from loops.skill_loop     import SkillLoop
from loops.prompt_loop    import PromptLoop
from loops.installer_loop import InstallerLoop
from loops.dev_loop       import DevLoop
from loops.evolution_loop import EvolutionLoop

log = get_logger("NexusTUI")

# ── Color palette ─────────────────────────────────────────────
NEXUS_GREEN  = "bright_green"
NEXUS_GOLD   = "yellow"
NEXUS_CYAN   = "bright_cyan"
NEXUS_RED    = "bright_red"
NEXUS_WHITE  = "bright_white"
NEXUS_DIM    = "grey50"

STATE_COLORS = {
    LoopState.IDLE:       "grey50",
    LoopState.RUNNING:    "bright_green",
    LoopState.VERIFYING:  "bright_cyan",
    LoopState.COMMITTING: "bright_yellow",
    LoopState.WAITING:    "grey70",
    LoopState.ERROR:      "bright_red",
    LoopState.PAUSED:     "orange3",
    LoopState.EVOLVING:   "bright_magenta",
}

STATE_ICONS = {
    LoopState.IDLE:       "○",
    LoopState.RUNNING:    "●",
    LoopState.VERIFYING:  "◎",
    LoopState.COMMITTING: "◆",
    LoopState.WAITING:    "◌",
    LoopState.ERROR:      "✗",
    LoopState.PAUSED:     "⏸",
    LoopState.EVOLVING:   "⟳",
}


# ═══════════════════════════════════════════════════════════════
# IDENTITY SPLASH SCREEN
# ═══════════════════════════════════════════════════════════════

class IdentityScreen(ModalScreen):
    """Full-screen Core Identity display shown on startup."""

    CSS = """
    IdentityScreen {
        align: center middle;
    }
    #identity-panel {
        width: 80%;
        max-height: 90%;
        border: double yellow;
        background: #0a0a0a;
        padding: 1 2;
    }
    """

    def compose(self) -> ComposeResult:
        with Container(id="identity-panel"):
            yield Markdown(f"""
```
{CORE_IDENTITY_BLOCK}
```
**{SYSTEM_NAME} {SYSTEM_VERSION}**
*{SYSTEM_SLOGAN}*

Press **ENTER** or **SPACE** to continue.
""")

    def on_key(self, event) -> None:
        if event.key in ("enter", "space", "escape"):
            self.dismiss()


# ═══════════════════════════════════════════════════════════════
# LOOP STATUS WIDGET
# ═══════════════════════════════════════════════════════════════

class LoopStatusWidget(Static):
    """Live status card for a single loop."""

    DEFAULT_CSS = """
    LoopStatusWidget {
        border: solid grey30;
        padding: 0 1;
        height: 7;
        margin: 0 0 1 0;
    }
    LoopStatusWidget.running {
        border: solid bright_green;
    }
    LoopStatusWidget.error {
        border: solid bright_red;
    }
    LoopStatusWidget.evolving {
        border: solid bright_magenta;
    }
    """

    def __init__(self, loop_name: str, **kwargs):
        super().__init__(**kwargs)
        self.loop_name   = loop_name
        self.loop_state  = LoopState.IDLE
        self.loop_msg    = "Initializing..."
        self.run_count   = 0
        self.error_count = 0

    def render(self) -> Text:
        icon  = STATE_ICONS.get(self.loop_state, "?")
        color = STATE_COLORS.get(self.loop_state, "white")
        name  = self.loop_name.replace("Loop", "")

        t = Text()
        t.append(f" {icon} ", style=f"bold {color}")
        t.append(f"{name:<12}", style=f"bold {NEXUS_WHITE}")
        t.append(f"[{self.loop_state.value}]\n",
                 style=f"{color}")
        t.append(f"   {self.loop_msg[:55]}\n",
                 style=NEXUS_DIM)
        t.append(f"   runs:{self.run_count}  errors:{self.error_count}",
                 style=NEXUS_DIM)
        return t

    def update_status(self, state: LoopState, msg: str,
                      runs: int = 0, errors: int = 0):
        self.loop_state  = state
        self.loop_msg    = msg
        self.run_count   = runs
        self.error_count = errors
        # Update CSS class
        self.remove_class("running", "error", "evolving")
        if state == LoopState.RUNNING:
            self.add_class("running")
        elif state == LoopState.ERROR:
            self.add_class("error")
        elif state == LoopState.EVOLVING:
            self.add_class("evolving")
        self.refresh()


# ═══════════════════════════════════════════════════════════════
# NODE INFO WIDGET
# ═══════════════════════════════════════════════════════════════

class NodeInfoWidget(Static):
    """Displays node hardware and config info."""

    DEFAULT_CSS = """
    NodeInfoWidget {
        border: solid grey30;
        padding: 0 1;
        height: auto;
    }
    """

    def __init__(self, config: NexusConfig, **kwargs):
        super().__init__(**kwargs)
        self.config = config

    def render(self) -> Text:
        n = self.config.node
        t = Text()
        t.append(" 🖥  NODE\n", style=f"bold {NEXUS_GOLD}")
        t.append(f"  Name:    {n.name}\n",         style=NEXUS_WHITE)
        t.append(f"  Profile: {n.profile}\n",       style=NEXUS_CYAN)
        t.append(f"  Role:    {n.role}\n",           style=NEXUS_DIM)
        t.append(f"  OS:      {n.os_type}\n",        style=NEXUS_DIM)
        t.append(f"  Arch:    {n.arch}\n",           style=NEXUS_DIM)
        t.append(f"  RAM:     {n.ram_gb}GB\n",       style=NEXUS_DIM)
        t.append(f"  CPU:     {n.cpu_cores} cores\n",style=NEXUS_DIM)
        t.append(f"  GPU:     {'✓' if n.gpu_available else '✗'}\n",
                 style=NEXUS_GREEN if n.gpu_available else NEXUS_DIM)
        t.append(f"  LLM:     {n.llm_backend}\n",   style=NEXUS_CYAN)
        t.append(f"  Gate:    {self.config.gate_mode}\n",
                 style=NEXUS_GOLD)
        return t


# ═══════════════════════════════════════════════════════════════
# MAIN TUI APP
# ═══════════════════════════════════════════════════════════════

class SmartNexusApp(App):
    """Smart Nexus M2M vSovereign — Command Center."""

    TITLE    = f"🌙 {SYSTEM_NAME} {SYSTEM_VERSION}"
    SUB_TITLE = SYSTEM_SLOGAN

    CSS = """
    Screen {
        background: #0d0d0d;
    }

    /* ── Layout ── */
    #main-layout {
        layout: horizontal;
        height: 1fr;
    }
    #left-panel {
        width: 32;
        min-width: 28;
        padding: 0 1;
        border-right: solid grey20;
    }
    #center-panel {
        width: 1fr;
        padding: 0 1;
    }
    #right-panel {
        width: 34;
        min-width: 28;
        padding: 0 1;
        border-left: solid grey20;
    }

    /* ── Header labels ── */
    .panel-header {
        color: yellow;
        text-style: bold;
        padding: 0 0 0 1;
        margin-bottom: 1;
    }

    /* ── Log ── */
    #main-log {
        height: 1fr;
        border: solid grey20;
        background: #050505;
    }

    /* ── Tabs ── */
    TabbedContent {
        height: 1fr;
    }
    TabPane {
        padding: 0;
    }

    /* ── Buttons ── */
    .ctrl-btn {
        margin: 0 1 0 0;
        min-width: 10;
    }
    #ctrl-bar {
        height: 3;
        padding: 0 1;
        border-top: solid grey20;
        align: left middle;
    }

    /* ── Identity display ── */
    #identity-display {
        height: 100%;
        overflow-y: auto;
        border: none;
    }

    /* ── Evolution table ── */
    DataTable {
        height: 1fr;
    }

    /* ── Stats panel ── */
    #stats-grid {
        layout: grid;
        grid-size: 2;
        grid-gutter: 1;
        padding: 1;
    }
    .stat-box {
        border: solid grey25;
        padding: 0 1;
        height: 5;
    }
    """

    BINDINGS = [
        Binding("q",   "quit",           "Quit",           show=True),
        Binding("i",   "show_identity",  "Identity",       show=True),
        Binding("r",   "force_all",      "Run All",        show=True),
        Binding("p",   "pause_all",      "Pause All",      show=True),
        Binding("s",   "show_skills",    "Skills",         show=True),
        Binding("e",   "show_evolution", "Evolution",      show=True),
        Binding("c",   "clear_log",      "Clear Log",      show=True),
        Binding("ctrl+s", "save_config", "Save Config",    show=False),
    ]

    def __init__(self, config: NexusConfig, cli_args: argparse.Namespace):
        super().__init__()
        self.config    = config
        self.cli_args  = cli_args
        self.loops: dict[str, object] = {}
        self.loop_widgets: dict[str, LoopStatusWidget] = {}
        self._tasks: list[asyncio.Task] = []
        self._start_time = datetime.datetime.now()

    # ── Compose ───────────────────────────────────────────────

    def compose(self) -> ComposeResult:
        yield Header()

        with Horizontal(id="main-layout"):

            # ── Left: Loop Status ──────────────────────────────
            with Vertical(id="left-panel"):
                yield Label("◈ LOOPS", classes="panel-header")
                for loop_name in [
                    "DevLoop", "SkillLoop", "PromptLoop",
                    "InstallerLoop", "EvolutionLoop"
                ]:
                    w = LoopStatusWidget(loop_name, id=f"lw-{loop_name}")
                    self.loop_widgets[loop_name] = w
                    yield w

                yield Label("◈ NODE", classes="panel-header")
                yield NodeInfoWidget(self.config, id="node-info")

            # ── Center: Tabs ───────────────────────────────────
            with Vertical(id="center-panel"):
                with TabbedContent(initial="tab-log"):

                    with TabPane("Live Log", id="tab-log"):
                        yield RichLog(
                            id="main-log",
                            highlight=True,
                            markup=True,
                            wrap=True,
                        )

                    with TabPane("Identity", id="tab-identity"):
                        yield ScrollableContainer(
                            Static(CORE_IDENTITY_BLOCK, id="identity-display"),
                        )

                    with TabPane("Skills", id="tab-skills"):
                        yield RichLog(id="skills-log", highlight=True, markup=True)

                    with TabPane("Evolution", id="tab-evolution"):
                        t = DataTable(id="evo-table")
                        t.add_columns("Name", "Source", "Score", "Status")
                        yield t

                    with TabPane("Dev Tasks", id="tab-tasks"):
                        t2 = DataTable(id="tasks-table")
                        t2.add_columns("ID", "Title", "Category", "Status", "Priority")
                        yield t2

                    with TabPane("Stats", id="tab-stats"):
                        with Container(id="stats-grid"):
                            yield Static("", id="stat-loops",  classes="stat-box")
                            yield Static("", id="stat-skills", classes="stat-box")
                            yield Static("", id="stat-prompts",classes="stat-box")
                            yield Static("", id="stat-evo",    classes="stat-box")

                # Control bar
                with Horizontal(id="ctrl-bar"):
                    yield Button("▶ Run All",   id="btn-run",     variant="success",
                                 classes="ctrl-btn")
                    yield Button("⏸ Pause",    id="btn-pause",   variant="warning",
                                 classes="ctrl-btn")
                    yield Button("⟳ Install",  id="btn-install", variant="primary",
                                 classes="ctrl-btn")
                    yield Button("⚡ Evolve",   id="btn-evolve",  variant="primary",
                                 classes="ctrl-btn")
                    yield Button("✗ Quit",      id="btn-quit",    variant="error",
                                 classes="ctrl-btn")

            # ── Right: Info ────────────────────────────────────
            with Vertical(id="right-panel"):
                yield Label("◈ ACTIVITY", classes="panel-header")
                yield RichLog(id="right-log", highlight=True, markup=True,
                              wrap=True)

        yield Footer()

    # ── On mount: init loops + show identity ──────────────────

    async def on_mount(self) -> None:
        audit("TUI_START", {"node": self.config.node.name})

        # Show identity splash
        await self.push_screen(IdentityScreen())

        # Initialize all loops
        self._init_loops()

        # Print identity to log
        self._log(f"[yellow]🌙 {SYSTEM_NAME} {SYSTEM_VERSION}[/]")
        self._log(f"[grey50]{SYSTEM_SLOGAN}[/]")
        self._log(f"[grey50]Node: {self.config.node.name} | "
                  f"Profile: {self.config.node.profile} | "
                  f"Gate: {self.config.gate_mode}[/]")
        self._log("[yellow]━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━[/]")

        # Start all loop tasks
        self._start_all_loops()

        # Start UI refresh timer
        self.set_interval(2.0, self._refresh_ui)
        self.set_interval(30.0, self._refresh_tables)

    def _init_loops(self):
        def make_callback(name: str):
            def cb(loop_name: str, state: LoopState, msg: str):
                self.call_from_thread(
                    self._on_loop_status, loop_name, state, msg
                )
            return cb

        skip_install = getattr(self.cli_args, "no_install", False)

        self.loops = {
            "DevLoop":       DevLoop(self.config,       make_callback("DevLoop")),
            "SkillLoop":     SkillLoop(self.config,     make_callback("SkillLoop")),
            "PromptLoop":    PromptLoop(self.config,    make_callback("PromptLoop")),
            "InstallerLoop": InstallerLoop(self.config, make_callback("InstallerLoop")),
            "EvolutionLoop": EvolutionLoop(self.config, make_callback("EvolutionLoop")),
        }

        if skip_install:
            self.loops["InstallerLoop"].pause()

    def _start_all_loops(self):
        loop = asyncio.get_event_loop()
        for name, lp in self.loops.items():
            task = loop.create_task(lp.start(), name=name)
            self._tasks.append(task)
            self._log(f"[green]▶ Started {name}[/]")

    # ── Loop status callback ───────────────────────────────────

    def _on_loop_status(self, loop_name: str, state: LoopState, msg: str):
        widget = self.loop_widgets.get(loop_name)
        if widget:
            lp = self.loops.get(loop_name)
            widget.update_status(
                state, msg,
                runs   = lp.run_count   if lp else 0,
                errors = lp.error_count if lp else 0,
            )
        # Log to right panel
        color = STATE_COLORS.get(state, "white")
        icon  = STATE_ICONS.get(state, "?")
        self._log_right(
            f"[{color}]{icon}[/{color}] "
            f"[grey70]{loop_name}[/]: {msg[:60]}"
        )
        # Also log key events to main log
        if state in (LoopState.COMMITTING, LoopState.ERROR, LoopState.EVOLVING):
            self._log(
                f"[{color}]{icon} {loop_name}: {msg[:80]}[/]"
            )

    # ── UI refresh ────────────────────────────────────────────

    def _refresh_ui(self):
        """Update stats panel every 2s."""
        try:
            stat_loops = self.query_one("#stat-loops", Static)
            lines = []
            for name, lp in self.loops.items():
                icon = STATE_ICONS.get(lp.state, "?")
                col  = STATE_COLORS.get(lp.state, "white")
                lines.append(
                    f"[{col}]{icon}[/{col}] {name[:14]}: "
                    f"[grey50]r={lp.run_count} e={lp.error_count}[/]"
                )
            stat_loops.update("\n".join(lines))
        except Exception:
            pass

        try:
            uptime = datetime.datetime.now() - self._start_time
            h, rem = divmod(int(uptime.total_seconds()), 3600)
            m, s   = divmod(rem, 60)
            stat_loops = self.query_one("#stat-loops", Static)
            # Already set above
        except Exception:
            pass

    def _refresh_tables(self):
        """Refresh DataTables every 30s."""
        self._refresh_evo_table()
        self._refresh_tasks_table()
        self._refresh_skills_log()

    def _refresh_evo_table(self):
        try:
            evo_loop = self.loops.get("EvolutionLoop")
            if not evo_loop:
                return
            table = self.query_one("#evo-table", DataTable)
            table.clear()
            for item in evo_loop.staged[-20:]:
                status = "deployed" if item.get("deployed") else (
                    "staged" if item.get("staged_at") else "discovered"
                )
                table.add_row(
                    item.get("name", "?")[:30],
                    item.get("source", "?"),
                    str(item.get("relevance_score", 0)),
                    status,
                )
        except Exception:
            pass

    def _refresh_tasks_table(self):
        try:
            dev_loop = self.loops.get("DevLoop")
            if not dev_loop:
                return
            table = self.query_one("#tasks-table", DataTable)
            table.clear()
            for task in dev_loop.tasks[-30:]:
                table.add_row(
                    task.get("id", "?")[:10],
                    task.get("title", "?")[:35],
                    task.get("category", "?"),
                    task.get("status", "?"),
                    str(task.get("priority", "?")),
                )
        except Exception:
            pass

    def _refresh_skills_log(self):
        try:
            skill_loop = self.loops.get("SkillLoop")
            if not skill_loop:
                return
            slog = self.query_one("#skills-log", RichLog)
            slog.clear()
            for name, meta in skill_loop.skills.items():
                slog.write(
                    f"[cyan]{name}[/]  "
                    f"[grey50]{meta.get('size_bytes', 0)} bytes | "
                    f"{len(meta.get('capabilities', []))} capabilities[/]"
                )
                for cap in meta.get("capabilities", [])[:3]:
                    slog.write(f"  [grey40]• {cap}[/]")
        except Exception:
            pass

    # ── Logging helpers ───────────────────────────────────────

    def _log(self, msg: str):
        try:
            log_widget = self.query_one("#main-log", RichLog)
            ts = datetime.datetime.now().strftime("%H:%M:%S")
            log_widget.write(f"[grey35]{ts}[/]  {msg}")
        except Exception:
            pass

    def _log_right(self, msg: str):
        try:
            log_widget = self.query_one("#right-log", RichLog)
            log_widget.write(msg)
        except Exception:
            pass

    # ── Button handlers ───────────────────────────────────────

    @on(Button.Pressed, "#btn-run")
    def action_force_all(self):
        for lp in self.loops.values():
            lp.resume()
        self._log("[green]▶ All loops resumed/forced[/]")

    @on(Button.Pressed, "#btn-pause")
    def action_pause_all(self):
        for lp in self.loops.values():
            lp.pause()
        self._log("[orange3]⏸ All loops paused[/]")

    @on(Button.Pressed, "#btn-install")
    async def action_force_install(self):
        lp = self.loops.get("InstallerLoop")
        if lp:
            lp.resume()
            self._log("[cyan]⟳ InstallerLoop triggered[/]")

    @on(Button.Pressed, "#btn-evolve")
    async def action_force_evolve(self):
        lp = self.loops.get("EvolutionLoop")
        if lp:
            lp.resume()
            self._log("[magenta]⚡ EvolutionLoop triggered[/]")

    @on(Button.Pressed, "#btn-quit")
    def action_quit(self):
        self.action_quit()

    # ── Key action methods ────────────────────────────────────

    def action_show_identity(self):
        self.push_screen(IdentityScreen())

    def action_show_skills(self):
        tabs = self.query_one(TabbedContent)
        tabs.active = "tab-skills"
        self._refresh_skills_log()

    def action_show_evolution(self):
        tabs = self.query_one(TabbedContent)
        tabs.active = "tab-evolution"
        self._refresh_evo_table()

    def action_clear_log(self):
        self.query_one("#main-log", RichLog).clear()

    def action_save_config(self):
        save_config(self.config)
        self._log("[green]✓ Config saved[/]")

    # ── Shutdown ──────────────────────────────────────────────

    async def action_quit(self):
        self._log("[red]Shutting down Smart Nexus M2M...[/]")
        for lp in self.loops.values():
            lp.stop()
        for task in self._tasks:
            task.cancel()
        audit("TUI_STOP", {"node": self.config.node.name})
        await asyncio.sleep(0.5)
        self.exit()


# ═══════════════════════════════════════════════════════════════
# CLI ENTRY POINT
# ═══════════════════════════════════════════════════════════════

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=f"{SYSTEM_NAME} {SYSTEM_VERSION} — {SYSTEM_SLOGAN}"
    )
    p.add_argument(
        "--node", choices=["surface", "hp", "termux", "generic"],
        help="Force node profile"
    )
    p.add_argument(
        "--gate", choices=["strict", "balanced", "permissive"],
        default=None, help="Override gate mode"
    )
    p.add_argument(
        "--no-install", action="store_true",
        help="Skip the installer loop"
    )
    p.add_argument(
        "--no-evolve", action="store_true",
        help="Skip the evolution loop"
    )
    p.add_argument(
        "--model", default=None,
        help="Override default LLM model"
    )
    p.add_argument(
        "--ollama-host", default=None,
        help="Override Ollama host URL"
    )
    p.add_argument(
        "--identity", action="store_true",
        help="Print identity block and exit"
    )
    return p.parse_args()


def main():
    args = parse_args()

    if args.identity:
        print(get_identity_block())
        sys.exit(0)

    # Load config
    config = load_config()

    # Apply CLI overrides
    if args.gate:
        config.gate_mode = args.gate
    if args.model:
        config.default_model = args.model
    if args.ollama_host:
        config.ollama_host = args.ollama_host
    if args.node:
        node_map = {
            "surface": "surface_pro5",
            "hp":      "hp_g7",
            "termux":  "termux",
            "generic": "generic_ubuntu",
        }
        config.node.profile = node_map[args.node]

    save_config(config)

    # Launch TUI
    app = SmartNexusApp(config=config, cli_args=args)
    app.run()


if __name__ == "__main__":
    main()
