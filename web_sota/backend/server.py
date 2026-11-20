"""FastAPI backend for the limx-robotics-mcp web dashboard."""

import asyncio
import sys
from contextlib import asynccontextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from web_sota.backend.log_buffer import activity_log
from web_sota.backend.routes.ai import router as ai_router
from web_sota.backend.routes.llm import router as llm_router
from web_sota.backend.routes.logging import router as logging_router
from web_sota.backend.routes.models import router as models_router
from web_sota.backend.routes.policies import router as policies_router
from web_sota.backend.routes.settings import router as settings_router
from web_sota.backend.routes.sim import router as sim_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.activity_log = activity_log
    log_dir = Path(__file__).resolve().parent.parent.parent / "logs"
    log_dir.mkdir(exist_ok=True)
    activity_log.start_file_watch(log_dir / "server.log")
    activity_log.info("server", "Server started")
    yield
    activity_log.info("server", "Server stopped")


app = FastAPI(title="limx-robotics-mcp", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:11045",
        "http://localhost:11045",
        "tauri://localhost",
        "http://tauri.localhost",
        "https://tauri.localhost",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(sim_router)
app.include_router(models_router)
app.include_router(policies_router)
app.include_router(logging_router)
app.include_router(llm_router)
app.include_router(settings_router)
app.include_router(ai_router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "limx-robotics-mcp"}


@app.get("/api/health")
async def api_health():
    return {"status": "ok"}


# Serve the built React app
dist_dir = Path(__file__).resolve().parents[1] / "dist"
if dist_dir.exists():
    app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="frontend")


def run_dev() -> None:
    import uvicorn

    uvicorn.run(
        "web_sota.backend.server:app", host="127.0.0.1", port=11044, log_level="info", reload=True
    )


if __name__ == "__main__":
    run_dev()


@app.get("/api/llm/providers")
async def llm_providers():
    import httpx

    result = {}
    for name, url in [
        ("ollama", "http://127.0.0.1:11434/api/tags"),
        ("lm_studio", "http://127.0.0.1:1234/v1/models"),
    ]:
        try:
            r = await asyncio.to_thread(httpx.get, url, timeout=3)
            if r.status_code == 200:
                data = r.json()
                if name == "ollama":
                    result[name] = [{"name": m["name"]} for m in data.get("models", [])]
                else:
                    result[name] = [{"name": m["id"]} for m in data.get("data", [])]
            else:
                result[name] = []
        except Exception:
            result[name] = []
    if not any(result.values()):
        result["ollama"] = [{"name": "llama3.2:3b"}]
    return result
