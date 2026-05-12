import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.background import BackgroundScheduler

from backend.database import create_schema, get_cursor_timestamp, run_seed_sql
from backend.detection import run_detection
from backend.pipeline import run_pipeline
from backend.routers import wallets, blocks, intelligence

# Set DISABLE_SCHEDULER=true on hosted deployments (Render, Fly.io, etc.)
# that only serve the API and don't run the pipeline.
# Leave unset locally to run the full scheduler.
_SCHEDULER_ENABLED = os.getenv("DISABLE_SCHEDULER", "").lower() not in ("1", "true", "yes")

scheduler = BackgroundScheduler(timezone="UTC")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    create_schema()
    run_seed_sql()
    if _SCHEDULER_ENABLED:
        now = datetime.now(timezone.utc)
        scheduler.add_job(run_pipeline, "interval", hours=1, id="pipeline",
                          max_instances=1, next_run_time=now)
        scheduler.start()
        print("[SCHEDULER] Pipeline job scheduled (hourly; detection runs inline after each batch)")
    else:
        print("[SCHEDULER] Disabled — API-only mode. Run the pipeline locally to push data.")
    yield
    if _SCHEDULER_ENABLED:
        scheduler.shutdown(wait=False)


app = FastAPI(title="Blockchain Intelligence API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(wallets.router)
app.include_router(blocks.router)
app.include_router(intelligence.router)


@app.get("/")
def root():
    return {"status": "online", "message": "Blockchain Intelligence Platform"}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "scheduler_running": scheduler.running,
        "last_processed_ts": get_cursor_timestamp(),
    }


@app.post("/pipeline/run")
def trigger_pipeline():
    """Manually kick off a pipeline batch (runs synchronously)."""
    try:
        run_pipeline()
        return {"status": "ok", "last_processed_ts": get_cursor_timestamp()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/pipeline/status")
def pipeline_status():
    job = scheduler.get_job("pipeline") if _SCHEDULER_ENABLED else None
    return {
        "last_processed_ts": get_cursor_timestamp(),
        "scheduler_running": scheduler.running if _SCHEDULER_ENABLED else False,
        "next_run": job.next_run_time.isoformat() if job and job.next_run_time else None,
    }


@app.post("/detection/run")
def trigger_detection():
    """Manually run the detection engine against current DB data."""
    try:
        run_detection()
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
