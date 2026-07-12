"""tide736.net の潮汐推算APIラッパー。

日本沿岸736港の潮汐推算値(気象庁データ由来ではなく独自計算、非公式)を取得する。
公式の潮汐表の代替にはならない旨が提供元に明記されているため、
本システムでも「目安」として扱い、安全に関わる最終判断は利用者に委ねる。
"""
from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass, asdict
from typing import Optional

import requests

from . import config

_MOON_TITLE_SCORE = {
    "大潮": 1.0,
    "中潮": 0.7,
    "小潮": 0.35,
    "長潮": 0.25,
    "若潮": 0.4,
}


@dataclass
class TideEvent:
    time: str  # "HH:MM"
    cm: float


@dataclass
class DayTide:
    date: str
    lows: list[TideEvent]
    highs: list[TideEvent]
    moon_title: Optional[str]  # 大潮/中潮/小潮/長潮/若潮
    moon_age: Optional[float]
    sun_rise: Optional[str]
    sun_set: Optional[str]
    tide_range_cm: Optional[float]
    tide_phase_score: float


def _cache_path(pc: int, hc: int, date: dt.date) -> "config.Path":
    return config.CACHE_DIR / f"tide_{pc}_{hc}_{date.isoformat()}.json"


def get_day_tide(pc: int, hc: int, date: dt.date) -> Optional[DayTide]:
    cache_file = _cache_path(pc, hc, date)
    if cache_file.exists():
        raw = json.loads(cache_file.read_text())
    else:
        params = {
            "pc": pc,
            "hc": hc,
            "yr": date.year,
            "mn": date.month,
            "dy": date.day,
            "rg": "day",
        }
        try:
            resp = requests.get(config.TIDE_API_BASE, params=params, timeout=10)
            resp.raise_for_status()
            raw = resp.json()
        except (requests.RequestException, ValueError):
            return None
        if raw.get("status") != 1:
            return None
        cache_file.write_text(json.dumps(raw, ensure_ascii=False))

    chart = raw.get("tide", {}).get("chart", {})
    day_key = date.isoformat()
    day_data = chart.get(day_key)
    if not day_data:
        return None

    lows = [TideEvent(e["time"], e["cm"]) for e in day_data.get("edd", [])]
    highs = [TideEvent(e["time"], e["cm"]) for e in day_data.get("flood", [])]
    moon = day_data.get("moon", {})
    sun = day_data.get("sun", {})

    moon_title = moon.get("title")
    tide_phase_score = _MOON_TITLE_SCORE.get(moon_title, 0.55)

    all_cm = [e.cm for e in lows] + [e.cm for e in highs]
    tide_range_cm = (max(all_cm) - min(all_cm)) if all_cm else None

    return DayTide(
        date=day_key,
        lows=lows,
        highs=highs,
        moon_title=moon_title,
        moon_age=float(moon["age"]) if moon.get("age") not in (None, "") else None,
        sun_rise=sun.get("rise"),
        sun_set=sun.get("set"),
        tide_range_cm=tide_range_cm,
        tide_phase_score=tide_phase_score,
    )
