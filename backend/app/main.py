from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import locations as loc_module
from .scoring import recommend, LocationResult

app = FastAPI(title="潮ナビ (shio-nabi) API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


def _serialize(r: LocationResult) -> dict:
    loc = r.location
    return {
        "id": loc.id,
        "name": loc.name,
        "prefecture": loc.prefecture,
        "area": loc.area,
        "lat": loc.lat,
        "lon": loc.lon,
        "substrate": loc.substrate,
        "brackish": loc.brackish,
        "target_species": loc.target_species,
        "difficulty": loc.difficulty,
        "access": loc.access,
        "notes": loc.notes,
        "static_cautions": loc.cautions,
        "score": r.score,
        "tide_phase": r.tide_phase,
        "low_tide_time": r.low_tide_time,
        "low_tide_cm": r.low_tide_cm,
        "recommended_window": r.recommended_window,
        "is_daytime": r.is_daytime,
        "night_alt_time": r.night_alt_time,
        "weather_source": r.weather_source,
        "weather_temp": r.weather_temp,
        "weather_precip_mm": r.weather_precip_mm,
        "weather_wind_kmh": r.weather_wind_kmh,
        "weather_note": r.weather_note,
        "species_note": r.species_note,
        "dynamic_cautions": r.dynamic_cautions,
        "map_url": f"https://www.google.com/maps/search/?api=1&query={loc.lat},{loc.lon}",
    }


@app.get("/api/prefectures")
def api_prefectures():
    return {"prefectures": loc_module.list_prefectures()}


@app.get("/api/recommend")
def api_recommend(
    date: str = Query(..., description="YYYY-MM-DD"),
    prefecture: Optional[str] = Query(None),
):
    try:
        target_date = dt.date.fromisoformat(date)
    except ValueError:
        raise HTTPException(status_code=400, detail="dateはYYYY-MM-DD形式で指定してください")

    min_date = dt.date(2015, 1, 1)
    max_date = dt.date.today() + dt.timedelta(days=365 * 2)
    if not (min_date <= target_date <= max_date):
        raise HTTPException(status_code=400, detail="指定できる日付の範囲外です")

    results = recommend(target_date, prefecture=prefecture)
    return {
        "date": date,
        "prefecture": prefecture,
        "count": len(results),
        "results": [_serialize(r) for r in results],
    }


FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
