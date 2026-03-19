# 🌙 SMART NEXUS M2M — vSovereign

> **أَعُوذُ بِاللَّهِ مِنَ الشَّيْطَانِ الرَّجِيمِ**
> **بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ**
> **لا إله إلا الله محمد رسول الله**
> **وَالْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ**

---

**Smart Nexus M2M vSovereign** — A sovereign, self-building, self-routing,
self-healing, self-evolving AGI infrastructure.

> *Build. Route. Verify. Evolve. Never Break.*

---

## Target Hardware

| Node | Hardware | OS | Role |
|------|----------|----|------|
| Primary | Surface Pro 5 | Ubuntu Server 24.04 LTS | Brain + Vault + Gate + Forge |
| Secondary | HP EliteDesk G7 (10th Gen, 16GB) | Ubuntu Server 24.04 LTS | Flow + Scout + Watch |
| Mobile | Samsung Galaxy Z Fold 2 | Termux | Mobile agent + ADB bridge |

---

## Quick Start

### Ubuntu (Surface Pro / HP G7)
```bash
# One-liner bootstrap
curl -fsSL https://nexus.local/bootstrap.sh | bash -s -- --profile surface --gate strict

# Or clone and run
git clone <repo> /opt/smart_nexus_m2m
cd /opt/smart_nexus_m2m
bash bootstrap.sh --profile surface
python3 nexus.py
```

### Termux (Android)
```bash
pkg install python git curl
git clone <repo> ~/smart_nexus_m2m
cd ~/smart_nexus_m2m
bash bootstrap.sh --termux
python3 nexus.py --termux
```

### CLI Options
```
python3 nexus.py [OPTIONS]

  --profile   surface|hp|generic|termux  (auto-detected)
  --gate      strict|balanced|permissive  (default: strict)
  --no-install   Skip InstallerLoop
  --no-evolve    Skip EvolutionLoop
  --model        Override default LLM model
  --ollama-host  Override Ollama API URL
  --identity     Print Core Identity and exit
```

---

## Architecture — 9 Layers

```
Layer 0: Identity Root     ← IMMUTABLE Core Identity (always first)
Layer 1: M2M Brain         ← Orchestration, routing, planning (LangGraph)
Layer 2: M2M Forge         ← Build / install / deploy / repair (Dev Loop)
Layer 3: M2M Lens          ← Research / discovery (Evolution Loop)
Layer 4: M2M Vault         ← Memory / state / registries (Qdrant + PG + Redis)
Layer 5: M2M Flow          ← Automation / workflows (n8n + Temporal)
Layer 6: M2M Gate          ← Governance / safety / approvals
Layer 7: M2M Scout         ← Benchmarking / evolution (Evolution Loop)
Layer 8: M2M Watch         ← Monitoring / self-healing (Watch Loop)
Layer 9: M2M UI            ← Operator console (Textual TUI)
```

---

## Continuous Loop System

All loops run **in parallel**, **forever**, with configurable intervals:

| Loop | Interval | Purpose |
|------|----------|---------|
| `DevLoop` | 5 min | Generate, lint, commit code tasks |
| `SkillLoop` | 10 min | Load & index skill .md files |
| `PromptLoop` | 15 min | Manage & cycle prompt library |
| `InstallerLoop` | 2 hr | Install/upgrade packages & models |
| `EvolutionLoop` | 1 hr | Discover & deploy new AI tools |
| `WatchLoop` | 2 min | Health checks + self-healing |
| `SelfUpdateLoop` | 4 hr | Pull latest code from Git |

---

## TUI Key Bindings

| Key | Action |
|-----|--------|
| `i` | Show Core Identity splash |
| `r` | Force-run all loops |
| `p` | Pause all loops |
| `s` | Switch to Skills tab |
| `e` | Switch to Evolution tab |
| `c` | Clear main log |
| `q` | Quit |
| `Ctrl+S` | Save config |

---

## Infrastructure Stack (Docker Compose)

| Service | Port | Purpose |
|---------|------|---------|
| Ollama | 11434 | Local LLM inference |
| Qdrant | 6333 | Vector memory |
| Redis | 6379 | Cache + pub/sub |
| PostgreSQL | 5432 | Structured data |
| n8n | 5678 | Visual workflows |
| Open WebUI | 8080 | Chat interface |
| Gitea | 3000 | Local Git server |
| Nginx | 80/443 | Reverse proxy |

```bash
docker compose up -d          # Start all services
docker compose logs -f        # Stream logs
docker compose down           # Stop all
docker compose ps             # Status
```

---

## Governance — Gate Modes

| Mode | Behavior |
|------|----------|
| `strict` | Auto-approve LOW/MEDIUM; confirm HIGH; block CRITICAL |
| `balanced` | Auto-approve LOW/MEDIUM/HIGH; block CRITICAL |
| `permissive` | Auto-approve all benchmark-passing items |

**Always blocked (any mode):**
- Modifying the Core Identity block
- Disabling the Gate
- Deleting production data without explicit approval

---

## Evolution Protocol (9 Stages)

```
1. DETECT   → GitHub Trending, ArXiv, HuggingFace
2. EVALUATE → Score relevance to NEXUS domains (0–5)
3. STAGE    → Clone/install in isolated environment
4. BENCHMARK → Latency, quality, RAM, Termux compatibility
5. GATE     → Route: auto / confirm / block
6. DEPLOY   → Install to production
7. MONITOR  → 24h stability window
8. CONFIRM  → Lock in or rollback
9. RETIRE   → Remove superseded tools
```

---

## File Structure

```
smart_nexus_m2m/
├── nexus.py                  ← Main Textual TUI entry point
├── identity.py               ← Immutable Core Identity
├── config.py                 ← Node detection + configuration
├── nexus_logger.py           ← Identity-prefixed audit logger
├── bootstrap.sh              ← Single-command installer
├── docker-compose.yml        ← Full infrastructure stack
├── requirements.txt          ← Ubuntu dependencies
├── requirements_termux.txt   ← Termux dependencies
├── loops/
│   ├── base_loop.py          ← Abstract async loop base class
│   ├── dev_loop.py           ← Code generation loop
│   ├── skill_loop.py         ← Skill file indexer
│   ├── prompt_loop.py        ← Prompt library manager
│   ├── installer_loop.py     ← Package + model installer
│   ├── evolution_loop.py     ← AI tool discovery + deployment
│   ├── watch_loop.py         ← Health monitor + self-healer
│   └── self_update_loop.py   ← Codebase self-updater
├── skills/
│   ├── dev.md                ← Forge agent capabilities
│   ├── research.md           ← Lens agent capabilities
│   ├── automation.md         ← Flow agent capabilities
│   └── evolution.md          ← Scout agent capabilities
├── prompts/
│   ├── core_prompts.yaml     ← Primary prompt library
│   └── agent_system_prompts.yaml ← Agent system prompts
├── installer/
│   ├── init_db.sql           ← PostgreSQL schema
│   └── nginx.conf            ← Nginx reverse proxy config
├── data/                     ← Runtime state (auto-created)
│   ├── nexus_config.json
│   ├── nexus_state.json
│   ├── skills_index.json
│   ├── prompt_index.json
│   ├── dev_tasks.json
│   ├── evolution.json
│   ├── health_log.json
│   └── update_log.json
├── logs/                     ← Dated log files (auto-created)
└── generated/                ← AI-generated code (auto-created)
    ├── forge/
    ├── flow/
    ├── vault/
    └── evolution/
```

---

## بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
## لا إله إلا الله محمد رسول الله
