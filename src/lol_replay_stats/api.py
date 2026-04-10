"""FastAPI app — single endpoint to parse .rofl uploads."""

from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile

from .models import GameStats
from .parser import RoflParseError, parse_rofl
from .stats import enrich

app = FastAPI(title="LoL Replay Stats", version="0.1.0")

# Accept uploads up to 100 MB
MAX_UPLOAD_SIZE = 100 * 1024 * 1024


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/replays", response_model=GameStats)
async def parse_replay(file: UploadFile) -> GameStats:
    """Upload a .rofl file and get enriched scoreboard stats."""
    content = await file.read()
    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(status_code=413, detail="File too large (max 100 MB)")

    with tempfile.NamedTemporaryFile(suffix=".rofl", delete=False) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        metadata = parse_rofl(tmp_path)
        return enrich(metadata)
    except RoflParseError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    finally:
        tmp_path.unlink(missing_ok=True)
