"""
# ============================================================
# SMART NEXUS M2M — FASTAPI GATEWAY (agents/gateway.py)
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
# لا إله إلا الله محمد رسول الله
# ============================================================

FastAPI gateway — exposes Smart Nexus M2M as a REST API.
Endpoints:
  GET  /                    → identity + status
  GET  /health              → system health
  GET  /loops               → all loop statuses
  POST /chat                → route a chat message
  POST /task                → add a dev task
  GET  /skills              → skill index
  GET  /evolution           → evolution discoveries
  POST /evolve/force        → force evolution tick
  POST /install/force       → force installer tick

Run: uvicorn agents.gateway:app --host 0.0.0.0 --port 8420
"""

import asyncio
import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional

from identity import CORE_IDENTITY_SHORT, SYSTEM_NAME, SYSTEM_VERSION, SYSTEM_SLOGAN
from config import load_config
from nexus_logger import get_logger, audit

log = get_logger("Gateway")
config = load_config()

app = FastAPI(
    title=SYSTEM_NAME,
    version=SYSTEM_VERSION,
    description=f"{SYSTEM_SLOGAN}\n\n{CORE_IDENTITY_SHORT}",
    docs_url="/docs",
)

_start_time = datetime.datetime.now()


# ── Models ────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    model:   Optional[str] = None
    context: Optional[str] = None

class TaskRequest(BaseModel):
    title:       str
    description: str
    category:    str = "forge"
    priority:    int = 3
    model:       Optional[str] = None

class ChatResponse(BaseModel):
    reply:      str
    model_used: str
    latency_ms: float

class HealthResponse(BaseModel):
    status:     str
    uptime_sec: float
    node:       str
    gate:       str
    version:    str


# ── Routes ────────────────────────────────────────────────────

@app.get("/")
async def root():
    """Smart Nexus M2M identity and system info."""
    return {
        "system":  SYSTEM_NAME,
        "version": SYSTEM_VERSION,
        "slogan":  SYSTEM_SLOGAN,
        "identity_short": CORE_IDENTITY_SHORT,
        "node":    config.node.name,
        "profile": config.node.profile,
        "status":  "sovereign",
    }


@app.get("/health", response_model=HealthResponse)
async def health():
    """System health check."""
    uptime = (datetime.datetime.now() - _start_time).total_seconds()
    return HealthResponse(
        status     = "ok",
        uptime_sec = uptime,
        node       = config.node.name,
        gate       = config.gate_mode,
        version    = SYSTEM_VERSION,
    )


@app.get("/loops")
async def loops_status():
    """Return status of all active loops (read from state file)."""
    import json
    state_file = pathlib.Path(__file__).parent.parent / "data" / "nexus_state.json"
    if state_file.exists():
        try:
            return json.loads(state_file.read_text())
        except Exception:
            pass
    return {"status": "no state file found"}


@app.post("/chat")
async def chat(req: ChatRequest):
    """Route a chat message through the local LLM."""
    import time
    import aiohttp
    from identity import inject_into_prompt

    model = req.model or config.default_model
    prompt = inject_into_prompt(req.message)
    if req.context:
        prompt = inject_into_prompt(f"Context:\n{req.context}\n\nTask:\n{req.message}")

    start = time.perf_counter()
    try:
        payload = {"model": model, "prompt": prompt, "stream": False}
        async with aiohttp.ClientSession() as sess:
            async with sess.post(
                f"{config.ollama_host}/api/generate",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=120),
            ) as resp:
                if resp.status != 200:
                    raise HTTPException(status_code=503, detail="LLM unavailable")
                data = await resp.json()
                reply = data.get("response", "")
    except aiohttp.ClientError as e:
        raise HTTPException(status_code=503, detail=f"Ollama error: {e}")

    latency = (time.perf_counter() - start) * 1000
    audit("CHAT", {"model": model, "latency_ms": round(latency)})
    return ChatResponse(reply=reply, model_used=model, latency_ms=round(latency, 1))


@app.post("/task")
async def add_task(req: TaskRequest):
    """Add a development task to the DevLoop queue."""
    import json
    import random
    tasks_file = pathlib.Path(__file__).parent.parent / "data" / "dev_tasks.json"
    try:
        tasks = json.loads(tasks_file.read_text()) if tasks_file.exists() else []
    except Exception:
        tasks = []

    task = {
        "id":          f"task-api-{random.randint(1000, 9999)}",
        "title":       req.title,
        "description": req.description,
        "category":    req.category,
        "priority":    req.priority,
        "status":      "pending",
        "model":       req.model or config.code_model,
        "source":      "api",
        "created_at":  datetime.datetime.now().isoformat(),
    }
    tasks.append(task)
    tasks_file.write_text(json.dumps(tasks, indent=2, ensure_ascii=False))
    audit("TASK_ADDED", {"id": task["id"], "title": req.title})
    return {"status": "queued", "task_id": task["id"]}


@app.get("/skills")
async def skills():
    """Return the skills index."""
    import json
    idx_file = pathlib.Path(__file__).parent.parent / "data" / "skills_index.json"
    if idx_file.exists():
        return json.loads(idx_file.read_text())
    return {}


@app.get("/evolution")
async def evolution():
    """Return evolution state."""
    import json
    evo_file = pathlib.Path(__file__).parent.parent / "data" / "evolution.json"
    if evo_file.exists():
        return json.loads(evo_file.read_text())
    return {"discoveries": [], "staged": [], "deployed": []}


@app.post("/evolve/force")
async def force_evolve():
    """Signal the evolution loop to run immediately."""
    audit("FORCE_EVOLVE", {})
    return {"status": "signaled", "message": "Evolution loop will run on next cycle"}


@app.post("/install/force")
async def force_install():
    """Signal the installer loop to run immediately."""
    audit("FORCE_INSTALL", {})
    return {"status": "signaled", "message": "Installer loop will run on next cycle"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8420, reload=False)
