from pathlib import Path
import json
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from engine_manager import EngineManager

BASE_DIR = Path(__file__).resolve().parent
manager = EngineManager(BASE_DIR)

app = FastAPI(title="AutoTube AI", version="0.1.0")
# For development only. Restrict origins before public production deployment.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

class RunRequest(BaseModel):
    engine_id: str
    prompt: str = ""
    context: dict = Field(default_factory=dict)

@app.get("/api/health")
def health():
    return {"ok": True, "app": "AutoTube AI", "mode": "offline-rules"}

@app.get("/api/engines")
def engines():
    return {"count": len(manager.list_engines()), "engines": manager.list_engines()}

@app.post("/api/run")
def run_engine(req: RunRequest):
    try:
        return {"engine_id": req.engine_id, "result": manager.run(req.engine_id, req.prompt, req.context)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Engine failed. Check server logs.") from exc

@app.get("/")
def home():
    return FileResponse(BASE_DIR / "web" / "index.html")

@app.get("/manifest.json")
def manifest():
    return FileResponse(BASE_DIR / "web" / "manifest.json")

@app.get("/health")
def health_alias():
    return {"ok": True}
