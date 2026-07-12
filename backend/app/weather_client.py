"""Open-Meteo(無料・APIキー不要)による天気データ取得。

予報範囲内なら予報API、過去日ならアーカイブAPI、
それ以外(遠い未来)は climatology.py の平年値にフォールバックする。
"""
from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from typing import Optional

import requests

from . import config, climatology

HOURLY_VARS = "temperature_2m,precipitation,windspeed_10m,weathercode"


@dataclass
class WeatherWindow:
    source: str  # "forecast" | "archive" | "climatology"
    temp_avg: Optional[float]
    precip_mm: Optional[float]
    windspeed_max: Optional[float]
    note: str


def _cache_path(lat: float, lon: float, date: dt.date, kind: str) -> "config.Path":
    return config.CACHE_DIR / f"wx_{kind}_{lat:.2f}_{lon:.2f}_{date.isoformat()}.json"


def _fetch_hourly(base_url: str, lat: float, lon: float, date: dt.date, kind: str) -> Optional[dict]:
    cache_file = _cache_path(lat, lon, date, kind)
    if cache_file.exists():
        return json.loads(cache_file.read_text())
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": HOURLY_VARS,
        "timezone": config.TZ_NAME,
        "start_date": date.isoformat(),
        "end_date": date.isoformat(),
    }
    try:
        resp = requests.get(base_url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError):
        return None
    if "hourly" not in data:
        return None
    # forecastは直近はキャッシュしない(値が更新され得る)。archiveのみ永続キャッシュ。
    if kind == "archive":
        cache_file.write_text(json.dumps(data, ensure_ascii=False))
    return data


def get_weather_for_window(
    lat: float, lon: float, date: dt.date, hour_start: int, hour_end: int
) -> WeatherWindow:
    today = dt.date.today()
    delta_days = (date - today).days

    hourly_data = None
    source = None
    if 0 <= delta_days <= config.FORECAST_HORIZON_DAYS:
        hourly_data = _fetch_hourly(config.OPEN_METEO_FORECAST, lat, lon, date, "forecast")
        source = "forecast"
    elif delta_days < 0:
        hourly_data = _fetch_hourly(config.OPEN_METEO_ARCHIVE, lat, lon, date, "archive")
        source = "archive"

    if hourly_data is not None:
        times = hourly_data["hourly"]["time"]
        temps = hourly_data["hourly"]["temperature_2m"]
        precs = hourly_data["hourly"]["precipitation"]
        winds = hourly_data["hourly"]["windspeed_10m"]

        window_temps, window_precs, window_winds = [], [], []
        for t, temp, prec, wind in zip(times, temps, precs, winds):
            hour = int(t[11:13])
            if hour_start <= hour <= hour_end:
                if temp is not None:
                    window_temps.append(temp)
                if prec is not None:
                    window_precs.append(prec)
                if wind is not None:
                    window_winds.append(wind)

        if window_temps:
            return WeatherWindow(
                source=source,
                temp_avg=round(sum(window_temps) / len(window_temps), 1),
                precip_mm=round(sum(window_precs), 1) if window_precs else 0.0,
                windspeed_max=round(max(window_winds), 1) if window_winds else None,
                note="予報データ" if source == "forecast" else "過去の実測データ",
            )

    # フォールバック: 平年値(季節傾向)
    clim = climatology.get_climatology(date.month)
    return WeatherWindow(
        source="climatology",
        temp_avg=(clim["temp_high"] + clim["temp_low"]) / 2,
        precip_mm=None,
        windspeed_max=None,
        note=f"平年値による目安({clim['note']})",
    )
