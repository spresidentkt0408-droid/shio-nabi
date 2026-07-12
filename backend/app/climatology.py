"""Open-Meteoの予報範囲外(先すぎる/古すぎる日付)で使う関西沿岸の平年値(概算)。

実測・予報データが取れない場合のフォールバックとして使用し、
結果には必ず「平年値による目安」である旨を明示する。
"""

# month -> (最高気温目安, 最低気温目安, 降水頻度 low/mid/high, 備考)
MONTHLY_CLIMATOLOGY = {
    1: {"temp_high": 9, "temp_low": 2, "precip_risk": "low", "note": "厳寒期。生き物の活動は低調。"},
    2: {"temp_high": 10, "temp_low": 2, "precip_risk": "low", "note": "まだ寒く生き物は少なめ。"},
    3: {"temp_high": 14, "temp_low": 5, "precip_risk": "low", "note": "徐々に活動が始まる時期。"},
    4: {"temp_high": 19, "temp_low": 10, "precip_risk": "low", "note": "活動期に入り観察しやすい。"},
    5: {"temp_high": 23, "temp_low": 15, "precip_risk": "mid", "note": "好シーズン。"},
    6: {"temp_high": 26, "temp_low": 19, "precip_risk": "high", "note": "梅雨で雨天が多い点に注意。"},
    7: {"temp_high": 30, "temp_low": 23, "precip_risk": "mid", "note": "梅雨明け後は好条件、熱中症に注意。"},
    8: {"temp_high": 33, "temp_low": 25, "precip_risk": "mid", "note": "猛暑・台風シーズン、早朝夕方が狙い目。"},
    9: {"temp_high": 29, "temp_low": 22, "precip_risk": "high", "note": "台風シーズン、モクズガニの好機でもある。"},
    10: {"temp_high": 23, "temp_low": 16, "precip_risk": "low", "note": "好シーズン、過ごしやすい。"},
    11: {"temp_high": 18, "temp_low": 10, "precip_risk": "low", "note": "活動終盤、暖かい日が狙い目。"},
    12: {"temp_high": 12, "temp_low": 5, "precip_risk": "low", "note": "活動は少なめ。"},
}


def get_climatology(month: int) -> dict:
    return MONTHLY_CLIMATOLOGY[month]
