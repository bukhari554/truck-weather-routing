"""Hourly forecasts from Open-Meteo.

Open-Meteo accepts many coordinates in one request, so checkpoints are
fetched in batches. Points are snapped to a 0.1 degree grid (about 7 miles),
which is close to the model resolution and lets nearby checkpoints, and
repeated searches, share cached results.
"""

from datetime import timedelta

from django.conf import settings
from django.core.cache import cache

from .http import get_json

BATCH = 50
HOURLY = "wind_speed_10m,rain,showers,snowfall"


def snap(lat, lon):
    return (round(lat, 1), round(lon, 1))


def _key(point, start_key, end_key):
    return f"wx:{point[0]},{point[1]}:{start_key}:{end_key}"


def _hour_key(dt):
    return dt.strftime("%Y-%m-%dT%H:00")


def _parse(block):
    h = block["hourly"]
    out = {}
    for i, t in enumerate(h["time"]):
        rain = (h["rain"][i] or 0) + (h["showers"][i] or 0)
        out[t] = {
            "wind_mph": h["wind_speed_10m"][i],
            "rain_in_hr": round(rain, 3),
            "snow_in_hr": h["snowfall"][i],
        }
    return out


def hourly(points, start, end):
    """Forecast for each (lat, lon) between two UTC datetimes.

    Returns {snapped_point: {"YYYY-MM-DDTHH:00": {wind_mph, rain_in_hr, snow_in_hr}}}.
    """
    start_key, end_key = _hour_key(start), _hour_key(end + timedelta(hours=1))
    unique = list(dict.fromkeys(snap(*p) for p in points))
    result, missing = {}, []
    for p in unique:
        hit = cache.get(_key(p, start_key, end_key))
        if hit is None:
            missing.append(p)
        else:
            result[p] = hit

    for i in range(0, len(missing), BATCH):
        chunk = missing[i : i + BATCH]
        data = get_json(
            settings.OPEN_METEO_URL,
            {
                "latitude": ",".join(str(p[0]) for p in chunk),
                "longitude": ",".join(str(p[1]) for p in chunk),
                "hourly": HOURLY,
                "wind_speed_unit": "mph",
                "precipitation_unit": "inch",
                "timezone": "GMT",
                "start_hour": start_key,
                "end_hour": end_key,
            },
            timeout=30,
        )
        blocks = data if isinstance(data, list) else [data]
        for p, block in zip(chunk, blocks):
            parsed = _parse(block)
            result[p] = parsed
            cache.set(_key(p, start_key, end_key), parsed, 60 * 30)
    return result


def at(forecast, point, when):
    """Conditions for a point at the forecast hour nearest to `when`."""
    series = forecast.get(snap(*point), {})
    rounded = (when + timedelta(minutes=30)).replace(minute=0, second=0, microsecond=0)
    return series.get(_hour_key(rounded))
