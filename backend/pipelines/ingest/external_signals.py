"""External signal fetcher: Open-Meteo weather for the 10 M5 store locations."""

import logging
import time
from datetime import date
from pathlib import Path
from typing import Dict, List

import requests

logger = logging.getLogger(__name__)

PROCESSED_DIR = Path("data/processed")

# M5 dataset date range (training + evaluation window)
M5_START = "2011-01-29"
M5_END = "2016-06-19"

# Approximate coordinates for each of the 10 M5 stores.
# M5 doesn't publish exact addresses; these use representative cities per state.
STORE_LOCATIONS: Dict[str, Dict] = {
    "CA_1": {"city": "Los Angeles",   "latitude": 34.05,  "longitude": -118.24},
    "CA_2": {"city": "San Diego",     "latitude": 32.72,  "longitude": -117.16},
    "CA_3": {"city": "San Francisco", "latitude": 37.77,  "longitude": -122.42},
    "CA_4": {"city": "Sacramento",    "latitude": 38.58,  "longitude": -121.49},
    "TX_1": {"city": "Houston",       "latitude": 29.76,  "longitude":  -95.37},
    "TX_2": {"city": "Dallas",        "latitude": 32.78,  "longitude":  -96.80},
    "TX_3": {"city": "San Antonio",   "latitude": 29.42,  "longitude":  -98.49},
    "WI_1": {"city": "Milwaukee",     "latitude": 43.04,  "longitude":  -87.91},
    "WI_2": {"city": "Madison",       "latitude": 43.07,  "longitude":  -89.39},
    "WI_3": {"city": "Green Bay",     "latitude": 44.52,  "longitude":  -88.02},
}

_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
_DAILY_VARS = "temperature_2m_max,temperature_2m_min,precipitation_sum"


def fetch_weather_for_store(
    store_id: str,
    start_date: str = M5_START,
    end_date: str = M5_END,
) -> List[Dict]:
    """Fetch historical daily weather from Open-Meteo for one M5 store.

    Returns a list of dicts: {store_id, date, temp_max, temp_min, precipitation}.
    Raises requests.HTTPError on non-2xx responses.
    """
    loc = STORE_LOCATIONS[store_id]
    params = {
        "latitude": loc["latitude"],
        "longitude": loc["longitude"],
        "start_date": start_date,
        "end_date": end_date,
        "daily": _DAILY_VARS,
        "timezone": "auto",
    }
    resp = requests.get(_ARCHIVE_URL, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    daily = data["daily"]
    return [
        {
            "store_id": store_id,
            "date": daily["time"][i],
            "temp_max": daily["temperature_2m_max"][i],
            "temp_min": daily["temperature_2m_min"][i],
            "precipitation": daily["precipitation_sum"][i],
        }
        for i in range(len(daily["time"]))
    ]


def fetch_and_save_weather(
    processed_dir: Path = PROCESSED_DIR,
    start_date: str = M5_START,
    end_date: str = M5_END,
    pause_seconds: float = 0.5,
) -> Path:
    """Fetch weather for all 10 M5 stores and save to weather.parquet.

    The Parquet schema is: store_id, date (str YYYY-MM-DD), temp_max,
    temp_min, precipitation.  Use pause_seconds to avoid hammering the
    free Open-Meteo API.
    """
    import polars as pl

    processed_dir.mkdir(parents=True, exist_ok=True)
    out_path = processed_dir / "weather.parquet"

    all_rows: List[Dict] = []
    for store_id, loc in STORE_LOCATIONS.items():
        logger.info(
            "Fetching weather for %s (%s) %s → %s",
            store_id, loc["city"], start_date, end_date,
        )
        rows = fetch_weather_for_store(store_id, start_date, end_date)
        all_rows.extend(rows)
        time.sleep(pause_seconds)

    df = pl.DataFrame(all_rows).with_columns(
        pl.col("date").cast(pl.Date)
    )
    df.write_parquet(out_path, compression="zstd")
    logger.info("Weather saved → %s  (%d rows)", out_path, len(all_rows))
    return out_path


def fetch_search_trends(keyword: str, timeframe: str = "today 3-m") -> List[Dict]:
    """Fetch Google Trends interest-over-time for a keyword.

    Returns list of dicts: {date, interest (0-100)}.
    Requires pytrends installed.
    """
    from pytrends.request import TrendReq

    pytrends = TrendReq(hl="en-US", tz=360)
    pytrends.build_payload([keyword], timeframe=timeframe)
    df = pytrends.interest_over_time()
    if df.empty:
        return []
    return (
        df.reset_index()[["date", keyword]]
        .rename(columns={keyword: "interest"})
        .to_dict("records")
    )
