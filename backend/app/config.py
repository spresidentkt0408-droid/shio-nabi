from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
BACKEND_DIR = APP_DIR.parent
DATA_DIR = BACKEND_DIR / "data"
CACHE_DIR = BACKEND_DIR / ".cache"
CACHE_DIR.mkdir(exist_ok=True)

LOCATIONS_FILE = DATA_DIR / "locations.json"

TIDE_API_BASE = "https://tide736.net/api/get_tide.php"
OPEN_METEO_FORECAST = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"

# タイムゾーン
TZ_NAME = "Asia/Tokyo"

# Open-Meteoの通常の予報範囲(日数)。これを超える未来日は気候平年値にフォールバックする。
FORECAST_HORIZON_DAYS = 15
