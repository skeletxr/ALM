"""
FastAPI server for the ALM Japandi frontend.

Routes:
    POST /api/analyze        -> accept an uploaded audio file, return { job_id }
    GET  /api/stream/{id}    -> Server-Sent Events stream of analysis events
    GET  /api/health         -> readiness probe

In production the built React app (frontend/dist) is served at /.
"""

import json
import os
import tempfile
import uuid

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles

import analyzer

app = FastAPI(title="ALM — Audio Intelligence")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# job_id -> { "path": str, "name": str }
_JOBS: dict[str, dict] = {}

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_FRONTEND_DIST = os.path.join(os.path.dirname(_THIS_DIR), "frontend", "dist")


@app.on_event("startup")
def _startup():
    # Warm the model so the first upload streams immediately.
    try:
        analyzer.warm_up()
    except Exception as e:  # noqa: BLE001
        print(f"[startup] model warm-up deferred: {e}")


@app.get("/api/health")
def health():
    return {"status": "ok", "model": analyzer.MODEL_ID}


@app.post("/api/analyze")
async def analyze_upload(file: UploadFile = File(...)):
    suffix = os.path.splitext(file.filename or "audio.wav")[1] or ".wav"
    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    try:
        tmp.write(await file.read())
    finally:
        tmp.close()

    job_id = uuid.uuid4().hex
    _JOBS[job_id] = {"path": tmp.name, "name": file.filename or "audio.wav"}
    return {"job_id": job_id}


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@app.get("/api/stream/{job_id}")
def stream(job_id: str):
    job = _JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Unknown job id")

    def event_generator():
        try:
            for event, data in analyzer.analyze(job["path"], job["name"]):
                yield _sse(event, data)
        except Exception as e:  # noqa: BLE001
            yield _sse("error", {"message": str(e)})
        finally:
            path = job.get("path")
            if path and os.path.exists(path):
                os.remove(path)
            _JOBS.pop(job_id, None)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# --- Static frontend (built) -------------------------------------------------

if os.path.isdir(_FRONTEND_DIST):
    app.mount(
        "/assets",
        StaticFiles(directory=os.path.join(_FRONTEND_DIST, "assets")),
        name="assets",
    )

    @app.get("/")
    def index():
        return FileResponse(os.path.join(_FRONTEND_DIST, "index.html"))
