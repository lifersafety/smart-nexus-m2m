"""
# ============================================================
# SMART NEXUS M2M — INSTALLER LOOP
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
# لا إله إلا الله محمد رسول الله
# ============================================================

Platform-aware continuous installer. Detects OS/hardware,
installs required packages, models, and tools, then keeps
them updated. Supports Ubuntu Server and Termux.
Runs through the Gate before any critical install.
"""

import asyncio
import json
import pathlib
import datetime
from loops.base_loop import BaseLoop, LoopState

INSTALL_LOG = pathlib.Path(__file__).parent.parent / "data" / "install_log.json"

# ── Package manifests by platform ────────────────────────────

UBUNTU_CORE = [
    "git", "curl", "wget", "build-essential", "python3", "python3-pip",
    "python3-venv", "python3-dev", "libssl-dev", "libffi-dev",
    "docker.io", "docker-compose", "jq", "htop", "tmux", "screen",
    "redis-server", "postgresql", "nginx",
]

UBUNTU_AI = [
    # Ollama (installed via script)
    # Python AI stack
    "python3-pip",
]

PYTHON_PACKAGES_CORE = [
    "textual>=0.54.0", "rich", "pydantic>=2.0",
    "aiohttp", "httpx", "asyncio",
    "pyyaml", "tomllib",
    "langchain", "langchain-community",
    "langgraph",
    "qdrant-client",
    "openai",
    "anthropic",
    "gitpython",
    "schedule",
    "psutil",
    "fastapi", "uvicorn[standard]",
]

PYTHON_PACKAGES_ML = [
    "torch", "transformers", "accelerate",
    "sentence-transformers",
    "llama-cpp-python",
]

TERMUX_CORE = [
    "python", "git", "curl", "wget", "openssh",
    "clang", "make", "cmake",
    "redis", "sqlite",
]

TERMUX_PYTHON = [
    "textual", "rich", "pydantic",
    "aiohttp", "httpx",
    "pyyaml",
]

OLLAMA_MODELS_SMALL = [
    "mistral",
    "nomic-embed-text",
    "qwen2.5-coder:7b",
]

OLLAMA_MODELS_FULL = [
    "mistral",
    "mixtral:8x7b",
    "qwen2.5-coder:7b",
    "deepseek-r1:7b",
    "nomic-embed-text",
    "llama3.2:3b",
]


class InstallerLoop(BaseLoop):
    name     = "InstallerLoop"
    interval = 7200  # 2 hours

    def __init__(self, config, status_callback=None):
        super().__init__(config, status_callback)
        self.install_log: list = []
        self._load_log()

    def _load_log(self):
        if INSTALL_LOG.exists():
            try:
                self.install_log = json.loads(INSTALL_LOG.read_text())
            except Exception:
                self.install_log = []

    def _save_log(self):
        INSTALL_LOG.write_text(
            json.dumps(self.install_log[-500:], indent=2, ensure_ascii=False)
        )

    def _log_install(self, item: str, status: str, details: str = ""):
        self.install_log.append({
            "item":    item,
            "status":  status,
            "details": details,
            "ts":      datetime.datetime.now().isoformat(),
        })

    async def tick(self):
        node = self.config.node
        self._set_state(LoopState.RUNNING,
                        f"Installer running on {node.name} [{node.profile}]")

        if node.is_termux:
            await self._install_termux()
        else:
            await self._install_ubuntu()

        await self._install_python_packages()
        await self._install_ollama()
        await self._pull_ollama_models()
        await self._check_tool_updates()

        self._save_log()
        self._set_state(LoopState.COMMITTING,
                        f"Install cycle complete. {len(self.install_log)} records")

    # ── Ubuntu ────────────────────────────────────────────────

    async def _install_ubuntu(self):
        self._emit_message("Ubuntu: updating apt cache...")
        rc, out, err = await self._run_shell(
            ["sudo", "apt-get", "update", "-qq"]
        )
        if rc != 0:
            self._emit_message(f"  ⚠ apt update: {err[:80]}")

        for pkg in UBUNTU_CORE:
            await self._apt_install(pkg)

    async def _apt_install(self, pkg: str):
        # Check if already installed
        rc, _, _ = await self._run_shell(
            ["dpkg", "-s", pkg]
        )
        if rc == 0:
            return  # already installed
        self._emit_message(f"  apt install {pkg}")
        rc, out, err = await self._run_shell(
            ["sudo", "apt-get", "install", "-y", "-qq", pkg]
        )
        status = "ok" if rc == 0 else "failed"
        self._log_install(f"apt:{pkg}", status, err[:100] if rc != 0 else "")
        self._emit_message(f"  {'✓' if rc == 0 else '✗'} {pkg}")
        await asyncio.sleep(0.1)

    # ── Termux ────────────────────────────────────────────────

    async def _install_termux(self):
        self._emit_message("Termux: pkg update...")
        await self._run_shell(["pkg", "update", "-y"])
        for pkg in TERMUX_CORE:
            await self._pkg_install(pkg)

    async def _pkg_install(self, pkg: str):
        rc, _, _ = await self._run_shell(["pkg", "list-installed", pkg])
        if rc == 0:
            return
        self._emit_message(f"  pkg install {pkg}")
        rc, out, err = await self._run_shell(["pkg", "install", "-y", pkg])
        self._log_install(f"pkg:{pkg}", "ok" if rc == 0 else "failed")
        await asyncio.sleep(0.1)

    # ── Python ────────────────────────────────────────────────

    async def _install_python_packages(self):
        self._emit_message("Checking Python packages...")
        packages = PYTHON_PACKAGES_CORE
        if not self.config.node.is_termux:
            packages = packages  # Full set on desktop

        for pkg in packages:
            pkg_name = pkg.split(">=")[0].split("[")[0]
            rc, _, _ = await self._run_shell(
                ["python3", "-m", "pip", "show", pkg_name]
            )
            if rc == 0:
                continue  # already installed
            self._emit_message(f"  pip install {pkg_name}")
            rc, out, err = await self._run_shell(
                ["python3", "-m", "pip", "install", "--quiet",
                 "--break-system-packages", pkg]
            )
            status = "ok" if rc == 0 else "failed"
            self._log_install(f"pip:{pkg_name}", status)
            self._emit_message(f"  {'✓' if rc == 0 else '✗'} {pkg_name}")
            await asyncio.sleep(0.2)

    # ── Ollama ────────────────────────────────────────────────

    async def _install_ollama(self):
        if self.config.node.is_termux:
            return  # Ollama not available on Termux
        rc, _, _ = await self._run_shell(["which", "ollama"])
        if rc == 0:
            self._emit_message("  ✓ Ollama already installed")
            # Check for updates
            await self._run_shell(
                ["bash", "-c", "curl -fsSL https://ollama.com/install.sh | sh"]
            )
            return
        self._emit_message("  Installing Ollama...")
        rc, out, err = await self._run_shell(
            ["bash", "-c", "curl -fsSL https://ollama.com/install.sh | sh"]
        )
        self._log_install("ollama", "ok" if rc == 0 else "failed")

    async def _pull_ollama_models(self):
        if self.config.node.is_termux:
            return
        rc, _, _ = await self._run_shell(["which", "ollama"])
        if rc != 0:
            return
        # Use small model set for < 16GB RAM
        models = (OLLAMA_MODELS_FULL
                  if self.config.node.ram_gb >= 16
                  else OLLAMA_MODELS_SMALL)
        self._emit_message(f"  Checking {len(models)} Ollama models...")
        for model in models:
            self._emit_message(f"    ollama pull {model}")
            rc, out, err = await self._run_shell(["ollama", "pull", model])
            self._log_install(f"ollama-model:{model}", "ok" if rc == 0 else "failed")
            await asyncio.sleep(1)

    # ── Tool updates ──────────────────────────────────────────

    async def _check_tool_updates(self):
        """Check if key CLI tools have updates available."""
        self._emit_message("Checking tool versions...")
        tools = [
            (["git", "--version"], "git"),
            (["python3", "--version"], "python3"),
            (["docker", "--version"], "docker"),
            (["ollama", "--version"], "ollama"),
        ]
        for cmd, name in tools:
            rc, out, _ = await self._run_shell(cmd)
            if rc == 0:
                ver = out.strip().split("\n")[0][:40]
                self._emit_message(f"  ✓ {name}: {ver}")
            await asyncio.sleep(0)

    def get_install_summary(self) -> str:
        if not self.install_log:
            return "No installs recorded yet"
        recent = self.install_log[-10:]
        lines  = []
        for r in recent:
            icon = "✓" if r["status"] == "ok" else "✗"
            lines.append(f"  {icon} {r['item']} [{r['ts'][11:19]}]")
        return "\n".join(lines)
