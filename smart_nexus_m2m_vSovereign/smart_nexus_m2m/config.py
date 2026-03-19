"""
# ============================================================
# SMART NEXUS M2M — CONFIG & NODE DETECTION
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
# لا إله إلا الله محمد رسول الله
# ============================================================
"""

import os
import platform
import subprocess
import json
import pathlib
from dataclasses import dataclass, field, asdict
from typing import Optional

# ── Paths ────────────────────────────────────────────────────
BASE_DIR     = pathlib.Path(__file__).parent
DATA_DIR     = BASE_DIR / "data"
LOGS_DIR     = BASE_DIR / "logs"
SKILLS_DIR   = BASE_DIR / "skills"
PROMPTS_DIR  = BASE_DIR / "prompts"
CONFIG_FILE  = DATA_DIR / "nexus_config.json"
STATE_FILE   = DATA_DIR / "nexus_state.json"

for _d in [DATA_DIR, LOGS_DIR, SKILLS_DIR, PROMPTS_DIR]:
    _d.mkdir(parents=True, exist_ok=True)


# ── Node profiles ─────────────────────────────────────────────
NODE_PROFILES = {
    "surface_pro5": {
        "name":     "Surface Pro 5",
        "os":       "ubuntu-server",
        "role":     "primary",
        "gpu":      False,
        "ram_gb":   16,
        "llm_backend": "ollama",
        "extra_packages": ["surface-linux-firmware"],
    },
    "hp_g7": {
        "name":     "HP EliteDesk G7 (10th Gen)",
        "os":       "ubuntu-server",
        "role":     "secondary",
        "gpu":      False,
        "ram_gb":   16,
        "llm_backend": "ollama",
        "extra_packages": [],
    },
    "termux": {
        "name":     "Termux (Android)",
        "os":       "termux",
        "role":     "mobile",
        "gpu":      False,
        "ram_gb":   8,
        "llm_backend": "llama.cpp",
        "extra_packages": ["proot-distro", "termux-api"],
    },
    "generic_ubuntu": {
        "name":     "Generic Ubuntu Server",
        "os":       "ubuntu-server",
        "role":     "worker",
        "gpu":      False,
        "ram_gb":   8,
        "llm_backend": "ollama",
        "extra_packages": [],
    },
}


@dataclass
class NodeInfo:
    name:           str = "Unknown"
    profile:        str = "generic_ubuntu"
    os_type:        str = "linux"
    arch:           str = "x86_64"
    ram_gb:         float = 8.0
    cpu_cores:      int = 4
    gpu_available:  bool = False
    llm_backend:    str = "ollama"
    role:           str = "worker"
    is_termux:      bool = False
    hostname:       str = "localhost"


@dataclass
class NexusConfig:
    node:             NodeInfo = field(default_factory=NodeInfo)
    ollama_host:      str = "http://localhost:11434"
    default_model:    str = "mistral"
    code_model:       str = "qwen2.5-coder:7b"
    embed_model:      str = "nomic-embed-text"
    github_token:     str = ""
    evolution_interval: int = 3600    # seconds
    dev_loop_interval:  int = 300
    skill_loop_interval: int = 600
    prompt_loop_interval: int = 900
    installer_interval:  int = 7200
    gate_mode:        str = "strict"   # strict | balanced | permissive
    local_first:      bool = True
    auto_commit:      bool = True
    auto_upgrade:     bool = False     # require gate for upgrades
    log_level:        str = "INFO"


def detect_node() -> NodeInfo:
    """Auto-detect which hardware node we're running on."""
    info = NodeInfo()
    info.hostname  = platform.node()
    info.arch      = platform.machine()
    info.cpu_cores = os.cpu_count() or 4

    # Detect Termux
    if os.path.exists("/data/data/com.termux"):
        info.is_termux   = True
        info.os_type     = "termux"
        info.profile     = "termux"
        info.role        = "mobile"
        info.llm_backend = "llama.cpp"
        info.name        = "Termux"
        try:
            mem = int(subprocess.check_output(
                ["getprop", "ro.config.physmem"], stderr=subprocess.DEVNULL
            ).decode().strip()) // (1024**3)
            info.ram_gb = float(max(mem, 4))
        except Exception:
            info.ram_gb = 8.0
        return info

    # Linux — try to read /proc/meminfo
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal"):
                    kb = int(line.split()[1])
                    info.ram_gb = round(kb / 1024 / 1024, 1)
                    break
    except Exception:
        pass

    # GPU detection
    try:
        subprocess.check_output(["nvidia-smi"], stderr=subprocess.DEVNULL)
        info.gpu_available = True
        info.llm_backend   = "vllm"
    except Exception:
        info.llm_backend = "ollama"

    # Hostname heuristics for known nodes
    hn = info.hostname.lower()
    if "surface" in hn:
        info.profile = "surface_pro5"
        info.role    = "primary"
        info.name    = "Surface Pro 5"
    elif "hp" in hn or "g7" in hn or "elitedesk" in hn:
        info.profile = "hp_g7"
        info.role    = "secondary"
        info.name    = "HP EliteDesk G7"
    else:
        info.profile = "generic_ubuntu"
        info.role    = "worker"
        info.name    = info.hostname

    info.os_type = "ubuntu-server"
    return info


def load_config() -> NexusConfig:
    """Load config from disk or create default."""
    cfg = NexusConfig(node=detect_node())
    if CONFIG_FILE.exists():
        try:
            raw = json.loads(CONFIG_FILE.read_text())
            # Merge stored values
            for k, v in raw.items():
                if k != "node" and hasattr(cfg, k):
                    setattr(cfg, k, v)
        except Exception:
            pass
    return cfg


def save_config(cfg: NexusConfig):
    d = asdict(cfg)
    CONFIG_FILE.write_text(json.dumps(d, indent=2, ensure_ascii=False))


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text())
        except Exception:
            pass
    return {}


def save_state(state: dict):
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False))
