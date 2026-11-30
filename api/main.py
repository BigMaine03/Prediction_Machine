"""FastAPI app for the UFC Prediction Machine.

Run from the repo root:
    uvicorn api.main:app --reload                  # live: your Postgres + models
    UFC_DEMO_MODE=1 uvicorn api.main:app --reload  # demo: sample data, no DB

Interactive docs: http://localhost:8000/docs
"""

import logging
from functools import lru_cache
from typing import List, Union

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from api import config
from api.demo_service import DemoService
from api.live_service import HostedService, LiveService, NotFound, ReadOnly
from api.schemas import (
    BoutPrediction,
    CardPrediction,
    EventSummary,
    FighterHit,
    FighterProfile,
    Health,
    Ledger,
    MatchupRequest,
)

log = logging.getLogger("ufc_api")

app = FastAPI(title="UFC Prediction Machine API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    # UFC_CORS_ORIGINS="*" on the hosted API: it's public, read-only, and uses no cookies.
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

Service = Union[LiveService, HostedService, DemoService]


@lru_cache(maxsize=1)
def get_service() -> Service:
    """One shared service for the whole app (dependency injection: tests can override this)."""
    if config.DEMO_MODE:
        return DemoService()
    return HostedService() if config.HOSTED else LiveService()


def _call(fn, *args, **kwargs):
    """Turn service errors into clean HTTP errors instead of 500 stack traces."""
    try:
        return fn(*args, **kwargs)
    except NotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ReadOnly as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except SystemExit as exc:
        # predict_card.py uses SystemExit for "no bouts" style errors; it must not stop the server.
        raise HTTPException(status_code=422, detail=str(exc) or "Prediction stopped early")
    except ModuleNotFoundError as exc:
        log.exception("Missing module")
        raise HTTPException(status_code=503, detail=f"Server is missing a module: {exc.name}")
    except Exception as exc:  # noqa: BLE001 - last-resort guard for the UI
        log.exception("Request failed")
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}")


# Endpoints are plain `def` (not `async def`) on purpose: model inference and
# psycopg2 are blocking, so FastAPI runs these in a thread pool.


@app.get("/", include_in_schema=False)
def root():
    return {"name": "UFC Prediction Machine API", "docs": "/docs", "health": "/api/health"}


@app.get("/api/health", response_model=Health)
def health(service: Service = Depends(get_service)):
    return Health(status="ok", mode=service.mode, hybrid=config.USE_HYBRID)


@app.get("/api/events/upcoming", response_model=List[EventSummary])
def upcoming_events(service: Service = Depends(get_service)):
    return _call(service.upcoming_events)


@app.get("/api/events/upcoming/{index}/predictions", response_model=CardPrediction)
def card_predictions(
    index: int,
    refresh: bool = Query(False, description="Ignore the cache and re-run the models"),
    service: Service = Depends(get_service),
):
    return _call(service.card_predictions, index, refresh)


@app.post("/api/predict/matchup", response_model=BoutPrediction)
def predict_matchup(req: MatchupRequest, service: Service = Depends(get_service)):
    if req.fighter_a_id == req.fighter_b_id:
        raise HTTPException(status_code=400, detail="Pick two different fighters")
    return _call(service.predict_matchup, req)


@app.get("/api/fighters", response_model=List[FighterHit])
def search_fighters(
    q: str = Query(..., min_length=2, max_length=60),
    limit: int = Query(10, ge=1, le=50),
    service: Service = Depends(get_service),
):
    return _call(service.search_fighters, q.strip(), limit)


@app.get("/api/fighters/{fighter_id}", response_model=FighterProfile)
def fighter_profile(fighter_id: int, service: Service = Depends(get_service)):
    return _call(service.fighter_profile, fighter_id)


@app.post("/api/ledger/update", response_model=Ledger)
def update_ledger_results(limit: int = Query(100, ge=1, le=1000), service: Service = Depends(get_service)):
    """Fetch results of finished cards from UFCStats and score pending picks. Takes a minute."""
    return _call(service.update_results, limit)


@app.get("/api/ledger", response_model=Ledger)
def ledger(limit: int = Query(100, ge=1, le=1000), service: Service = Depends(get_service)):
    return _call(service.ledger, limit)
