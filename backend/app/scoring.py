"""潮汐×季節×天候×時間帯を統合して、日付ごとのおすすめ度をスコアリングするコアロジック。"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Optional

from . import tide_client, weather_client, locations as loc_module
from .locations import Location
from .tide_client import DayTide, TideEvent

DAY_START_HOUR = 5
DAY_END_HOUR = 19
WINDOW_MINUTES = 90  # 干潮時刻の前後何分をベストタイムとするか


def _parse_hm(s: str) -> tuple[int, int]:
    h, m = s.split(":")
    return int(h), int(m)


def _is_daytime(hm: tuple[int, int]) -> bool:
    return DAY_START_HOUR <= hm[0] <= DAY_END_HOUR


def _exposure_score(cm: float) -> float:
    """干潮時の潮位(cm)が低いほど広く干出し好条件、という前提のスコア(0-1)。"""
    if cm < 20:
        return 1.0
    if cm < 50:
        return 0.8
    if cm < 90:
        return 0.5
    if cm < 130:
        return 0.25
    return 0.1


def _season_score(best_months: list[int], month: int) -> float:
    if month in best_months:
        return 1.0
    dist = min(min(abs(month - m), 12 - abs(month - m)) for m in best_months)
    if dist == 1:
        return 0.55
    if dist == 2:
        return 0.25
    return 0.05


def _temp_score(temp: Optional[float]) -> float:
    if temp is None:
        return 0.5
    if 15 <= temp <= 29:
        return 1.0
    if 10 <= temp < 15 or 29 < temp <= 33:
        return 0.7
    if 5 <= temp < 10 or 33 < temp <= 36:
        return 0.4
    return 0.15


def _precip_score(mm: Optional[float]) -> float:
    if mm is None:
        return 0.6
    if mm <= 0.2:
        return 1.0
    if mm <= 2:
        return 0.7
    if mm <= 8:
        return 0.35
    return 0.1


def _wind_score(kmh: Optional[float]) -> float:
    if kmh is None:
        return 0.6
    if kmh <= 15:
        return 1.0
    if kmh <= 25:
        return 0.7
    if kmh <= 35:
        return 0.4
    return 0.15


def _fmt_time(hm: tuple[int, int]) -> str:
    return f"{hm[0]:02d}:{hm[1]:02d}"


def _window_str(hm: tuple[int, int]) -> tuple[str, int, int]:
    """干潮時刻の前後WINDOW_MINUTES分のおすすめ時間帯文字列と、時間帯検索用のhour範囲を返す。

    表示用の時刻は日をまたいでもそのまま出すが、天気検索用のhour範囲は
    対象日(00:00-23:00)の範囲にクランプする。クランプせず日をまたいだ
    hour同士(例: start=23, end=1)を渡すと start_h<=end_h の前提が崩れ、
    weather_client側のフィルタが常に空集合になってしまうため。
    """
    base = dt.datetime(2000, 1, 1, hm[0], hm[1])
    start = base - dt.timedelta(minutes=WINDOW_MINUTES)
    end = base + dt.timedelta(minutes=WINDOW_MINUTES)
    start_h = 0 if start.date() < base.date() else start.hour
    end_h = 23 if end.date() > base.date() else end.hour
    return f"{start.strftime('%H:%M')}〜{end.strftime('%H:%M')}", start_h, end_h


@dataclass
class LocationResult:
    location: Location
    score: float
    tide_phase: Optional[str]
    low_tide_time: str
    low_tide_cm: float
    recommended_window: str
    is_daytime: bool
    night_alt_time: Optional[str]
    weather_source: str
    weather_temp: Optional[float]
    weather_precip_mm: Optional[float]
    weather_wind_kmh: Optional[float]
    weather_note: str
    species_note: str
    dynamic_cautions: list[str] = field(default_factory=list)


def _pick_low_tide(tide: DayTide, night_active: bool) -> tuple[TideEvent, bool, Optional[TideEvent]]:
    lows = tide.lows
    day_candidates = [e for e in lows if _is_daytime(_parse_hm(e.time))]
    night_candidates = [e for e in lows if not _is_daytime(_parse_hm(e.time))]

    if day_candidates:
        chosen = min(day_candidates, key=lambda e: e.cm)
        is_daytime = True
    else:
        chosen = min(lows, key=lambda e: e.cm)
        is_daytime = _is_daytime(_parse_hm(chosen.time))

    night_alt = None
    if night_active and night_candidates:
        night_alt = min(night_candidates, key=lambda e: e.cm)

    return chosen, is_daytime, night_alt


def _dynamic_cautions(weather: weather_client.WeatherWindow, month: int) -> list[str]:
    cautions = []
    if weather.precip_mm is not None and weather.precip_mm >= 8:
        cautions.append("まとまった雨の予報。増水・濁りのおそれがあるため無理をせず中止も検討してください。")
    elif weather.precip_mm is not None and weather.precip_mm >= 2:
        cautions.append("小雨程度の予報。念のため雨具があると安心です。")
    if weather.windspeed_max is not None and weather.windspeed_max >= 35:
        cautions.append("強風の予報。海が荒れる可能性があるため注意してください。")
    if weather.temp_avg is not None and weather.temp_avg >= 33:
        cautions.append("猛暑が予想されます。熱中症対策(飲料・日陰・休憩)を忘れずに。")
    if weather.temp_avg is not None and weather.temp_avg <= 8:
        cautions.append("気温が低く生き物の活動は控えめな時期です。")
    if month in (8, 9, 10):
        cautions.append("台風シーズンです。荒天が予想される日は予定を変更してください。")
    return cautions


def recommend(
    target_date: dt.date, prefecture: Optional[str] = None
) -> list[LocationResult]:
    all_locations = loc_module.load_locations()
    if prefecture:
        all_locations = [l for l in all_locations if l.prefecture == prefecture]

    results: list[LocationResult] = []
    for loc in all_locations:
        tide = tide_client.get_day_tide(loc.tide_station.pc, loc.tide_station.hc, target_date)
        if tide is None or not tide.lows:
            continue

        chosen, is_daytime, night_alt = _pick_low_tide(tide, loc.night_active)
        chosen_hm = _parse_hm(chosen.time)
        window_str, hour_start, hour_end = _window_str(chosen_hm)

        weather = weather_client.get_weather_for_window(
            loc.lat, loc.lon, target_date, hour_start, hour_end
        )

        tide_component = 0.6 * tide.tide_phase_score + 0.4 * _exposure_score(chosen.cm)
        season_component = _season_score(loc.best_months, target_date.month)
        if weather.source == "climatology":
            weather_component = _temp_score(weather.temp_avg)
        else:
            weather_component = (
                0.4 * _temp_score(weather.temp_avg)
                + 0.35 * _precip_score(weather.precip_mm)
                + 0.25 * _wind_score(weather.windspeed_max)
            )
        if is_daytime:
            time_component = 1.0
        elif loc.night_active:
            time_component = 0.75
        else:
            time_component = 0.3

        overall = 100 * (
            0.35 * tide_component
            + 0.25 * season_component
            + 0.20 * weather_component
            + 0.20 * time_component
        )

        if target_date.month in loc.best_months:
            species_note = "この時期は狙い目のシーズンです。"
        else:
            species_note = "この時期はシーズンからやや外れています(生き物は少なめかも)。"

        results.append(
            LocationResult(
                location=loc,
                score=round(overall, 1),
                tide_phase=tide.moon_title,
                low_tide_time=chosen.time,
                low_tide_cm=chosen.cm,
                recommended_window=window_str,
                is_daytime=is_daytime,
                night_alt_time=night_alt.time if night_alt else None,
                weather_source=weather.source,
                weather_temp=weather.temp_avg,
                weather_precip_mm=weather.precip_mm,
                weather_wind_kmh=weather.windspeed_max,
                weather_note=weather.note,
                species_note=species_note,
                dynamic_cautions=_dynamic_cautions(weather, target_date.month),
            )
        )

    results.sort(key=lambda r: r.score, reverse=True)
    return results
