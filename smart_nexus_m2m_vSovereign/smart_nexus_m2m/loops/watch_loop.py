"""
# ============================================================
# SMART NEXUS M2M — WATCH LOOP (Health + Self-Healing)
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
# لا إله إلا الله محمد رسول الله
# ============================================================
"""

import asyncio
import json
import datetime
import pathlib
import psutil
from loops.base_loop import BaseLoop, LoopState

HEALTH_LOG = pathlib.Path(__file__).parent.parent / "data" / "health_log.json"

THRESHOLDS = {
    "disk_warn_pct":    80,
    "disk_crit_pct":    90,
    "ram_warn_pct":     85,
    "ram_crit_pct":     95,
    "cpu_warn_pct":     85,
    "loop_idle_mult":   2.5,   # trigger restart if idle > N × interval
    "ollama_timeout":   10,
}


class WatchLoop(BaseLoop):
    name     = "WatchLoop"
    interval = 120  # 2 minutes

    def __init__(self, config, loop_registry: dict = None, status_callback=None):
        super().__init__(config, status_callback)
        self.loop_registry  = loop_registry or {}   # name → BaseLoop
        self.health_records: list = []
        self.repair_log: list = []
        self._load_log()

    def _load_log(self):
        if HEALTH_LOG.exists():
            try:
                d = json.loads(HEALTH_LOG.read_text())
                self.health_records = d.get("health", [])
                self.repair_log     = d.get("repairs", [])
            except Exception:
                pass

    def _save_log(self):
        HEALTH_LOG.write_text(json.dumps({
            "health":  self.health_records[-200:],
            "repairs": self.repair_log[-50:],
        }, indent=2, ensure_ascii=False))

    async def tick(self):
        self._set_state(LoopState.RUNNING, "Health check cycle...")

        report = {
            "ts":         datetime.datetime.now().isoformat(),
            "components": {}
        }

        # ── System resources ────────────────────────────────
        report["components"]["cpu"]  = self._check_cpu()
        report["components"]["ram"]  = self._check_ram()
        report["components"]["disk"] = self._check_disk()

        # ── Ollama ──────────────────────────────────────────
        report["components"]["ollama"] = await self._check_ollama()

        # ── Redis ───────────────────────────────────────────
        report["components"]["redis"] = await self._check_redis()

        # ── Docker ──────────────────────────────────────────
        report["components"]["docker"] = await self._check_docker()

        # ── Loops ───────────────────────────────────────────
        report["components"]["loops"] = self._check_loops()

        # Compute overall status
        statuses = [c.get("status", "ok") for c in report["components"].values()
                    if isinstance(c, dict)]
        if "critical" in statuses:
            report["overall"] = "critical"
        elif "warn" in statuses:
            report["overall"] = "warn"
        else:
            report["overall"] = "ok"

        self.health_records.append(report)
        self._save_log()

        # Self-heal where possible
        await self._self_heal(report)

        status_icon = {"ok": "✓", "warn": "⚠", "critical": "✗"}.get(
            report["overall"], "?"
        )
        self._set_state(
            LoopState.IDLE,
            f"{status_icon} Health: {report['overall'].upper()} "
            f"| CPU:{report['components']['cpu'].get('value','?')}% "
            f"RAM:{report['components']['ram'].get('value','?')}%"
        )

    # ── Component checks ──────────────────────────────────────

    def _check_cpu(self) -> dict:
        pct = psutil.cpu_percent(interval=1)
        status = "ok"
        if pct >= THRESHOLDS["cpu_warn_pct"]:
            status = "warn"
        return {"status": status, "value": pct, "unit": "%"}

    def _check_ram(self) -> dict:
        mem = psutil.virtual_memory()
        pct = mem.percent
        status = "ok"
        if pct >= THRESHOLDS["ram_crit_pct"]:
            status = "critical"
        elif pct >= THRESHOLDS["ram_warn_pct"]:
            status = "warn"
        return {
            "status":    status,
            "value":     pct,
            "used_gb":   round(mem.used / 1e9, 1),
            "total_gb":  round(mem.total / 1e9, 1),
        }

    def _check_disk(self) -> dict:
        try:
            usage = psutil.disk_usage("/")
            pct = usage.percent
            status = "ok"
            if pct >= THRESHOLDS["disk_crit_pct"]:
                status = "critical"
            elif pct >= THRESHOLDS["disk_warn_pct"]:
                status = "warn"
            return {
                "status":   status,
                "value":    pct,
                "free_gb":  round(usage.free / 1e9, 1),
                "total_gb": round(usage.total / 1e9, 1),
            }
        except Exception:
            return {"status": "warn", "error": "disk check failed"}

    async def _check_ollama(self) -> dict:
        try:
            import aiohttp
            url = f"{self.config.ollama_host}/api/tags"
            async with aiohttp.ClientSession() as sess:
                async with sess.get(
                    url, timeout=aiohttp.ClientTimeout(
                        total=THRESHOLDS["ollama_timeout"]
                    )
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        models = [m["name"] for m in data.get("models", [])]
                        return {
                            "status": "ok",
                            "models": models[:5],
                            "count":  len(models),
                        }
                    return {"status": "warn", "http": resp.status}
        except Exception as exc:
            return {"status": "critical", "error": str(exc)[:60]}

    async def _check_redis(self) -> dict:
        if self.config.node.is_termux:
            return {"status": "ok", "note": "redis check skipped on Termux"}
        try:
            import redis.asyncio as aioredis
            r = aioredis.from_url("redis://localhost:6379", socket_timeout=3)
            pong = await r.ping()
            info = await r.info("memory")
            await r.aclose()
            return {
                "status":    "ok" if pong else "critical",
                "used_mb":   round(info.get("used_memory", 0) / 1e6, 1),
            }
        except Exception as exc:
            return {"status": "warn", "error": str(exc)[:60]}

    async def _check_docker(self) -> dict:
        if self.config.node.is_termux:
            return {"status": "ok", "note": "docker check skipped on Termux"}
        rc, out, err = await self._run_shell(["docker", "ps", "--format", "{{.Names}}"])
        if rc != 0:
            return {"status": "warn", "error": "docker not running"}
        containers = [c for c in out.strip().split("\n") if c]
        nexus_containers = [c for c in containers if "nexus" in c]
        return {
            "status":     "ok" if nexus_containers else "warn",
            "containers": nexus_containers,
            "count":      len(nexus_containers),
        }

    def _check_loops(self) -> dict:
        results = {}
        now = datetime.datetime.now()
        for name, lp in self.loop_registry.items():
            idle_secs = None
            if lp.last_run:
                idle_secs = (now - lp.last_run).total_seconds()
            max_idle = lp.interval * THRESHOLDS["loop_idle_mult"]
            status = "ok"
            if lp.state == LoopState.ERROR:
                status = "critical"
            elif idle_secs and idle_secs > max_idle:
                status = "warn"
            results[name] = {
                "status":     status,
                "state":      lp.state.value,
                "idle_secs":  round(idle_secs, 0) if idle_secs else None,
                "error_count": lp.error_count,
            }
        return results

    # ── Self-healing ──────────────────────────────────────────

    async def _self_heal(self, report: dict):
        """Attempt automated repairs based on health report."""
        comps = report.get("components", {})

        # Disk cleanup
        disk = comps.get("disk", {})
        if disk.get("status") in ("warn", "critical"):
            await self._clean_disk()

        # Restart stuck loops
        loop_health = comps.get("loops", {})
        if isinstance(loop_health, dict):
            for name, info in loop_health.items():
                if info.get("status") == "critical" and name in self.loop_registry:
                    self._emit_message(f"  Self-heal: restarting {name}")
                    self.loop_registry[name].resume()
                    self._log_repair(name, "loop_restart")

        # Restart Ollama if critical
        ollama = comps.get("ollama", {})
        if ollama.get("status") == "critical" and not self.config.node.is_termux:
            self._emit_message("  Self-heal: restarting Ollama service")
            await self._run_shell(["sudo", "systemctl", "restart", "ollama"])
            self._log_repair("ollama", "service_restart")

    async def _clean_disk(self):
        """Free disk space by cleaning logs and temp files."""
        self._emit_message("  Disk cleanup: removing old logs and temp files")
        log_dir = pathlib.Path(__file__).parent.parent / "logs"
        cutoff  = datetime.datetime.now() - datetime.timedelta(days=7)
        removed = 0
        for f in log_dir.glob("nexus_*.log"):
            try:
                if datetime.datetime.fromtimestamp(f.stat().st_mtime) < cutoff:
                    f.unlink()
                    removed += 1
            except Exception:
                pass
        if removed:
            self._emit_message(f"  Removed {removed} old log files")
        # Docker prune
        if not self.config.node.is_termux:
            await self._run_shell(["docker", "image", "prune", "-f"])
            await self._run_shell(["docker", "volume", "prune", "-f"])

    def _log_repair(self, component: str, action: str):
        self.repair_log.append({
            "ts":        datetime.datetime.now().isoformat(),
            "component": component,
            "action":    action,
        })

    def get_latest_health(self) -> dict:
        if self.health_records:
            return self.health_records[-1]
        return {"overall": "unknown"}
