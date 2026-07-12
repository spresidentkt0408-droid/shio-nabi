from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Optional

from . import config


@dataclass
class TideStation:
    pc: int
    hc: int
    name: str


@dataclass
class Location:
    id: str
    name: str
    prefecture: str
    area: str
    lat: float
    lon: float
    substrate: str
    brackish: bool
    tide_station: TideStation
    target_species: list[str]
    best_months: list[int]
    night_active: bool
    difficulty: str
    access: str
    notes: str
    cautions: list[str]


_CACHE: Optional[list[Location]] = None


def load_locations() -> list[Location]:
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    raw = json.loads(config.LOCATIONS_FILE.read_text())
    locations = []
    for item in raw:
        ts = TideStation(**item["tide_station"])
        loc = Location(
            id=item["id"],
            name=item["name"],
            prefecture=item["prefecture"],
            area=item["area"],
            lat=item["lat"],
            lon=item["lon"],
            substrate=item["substrate"],
            brackish=item["brackish"],
            tide_station=ts,
            target_species=item["target_species"],
            best_months=item["best_months"],
            night_active=item["night_active"],
            difficulty=item["difficulty"],
            access=item["access"],
            notes=item["notes"],
            cautions=item["cautions"],
        )
        locations.append(loc)
    _CACHE = locations
    return locations


def list_prefectures() -> list[str]:
    seen = []
    for loc in load_locations():
        if loc.prefecture not in seen:
            seen.append(loc.prefecture)
    return seen
