"""Route options from OSRM.

The public OSRM server often returns only one or two alternatives. To always
offer three choices we add detour routes through a via point placed to the
left and right of the straight line between origin and destination, then
drop any that are near-duplicates of a route we already have.
"""

import math

from django.conf import settings
from django.core.cache import cache

from .geo import haversine_miles
from .http import get_json

METERS_PER_MILE = 1609.344
WANTED = 3


def _fetch(points, alternatives):
    coords = ";".join(f"{p['lon']:.5f},{p['lat']:.5f}" for p in points)
    key = f"osrm:{coords}:{alternatives}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    data = get_json(
        f"{settings.OSRM_URL}/route/v1/driving/{coords}",
        {
            "alternatives": "3" if alternatives else "false",
            "overview": "full",
            "geometries": "geojson",
            "annotations": "distance,duration",
            "steps": "false",
        },
        timeout=30,
    )
    routes = data.get("routes", []) if data.get("code") == "Ok" else []
    cache.set(key, routes, 60 * 60 * 6)
    return routes


def _normalise(raw):
    """Flatten OSRM legs into one coordinate list with per-segment distance/duration."""
    coords = [(lat, lon) for lon, lat in raw["geometry"]["coordinates"]]
    seg_dist, seg_dur = [], []
    for leg in raw["legs"]:
        ann = leg["annotation"]
        seg_dist.extend(ann["distance"])
        seg_dur.extend(ann["duration"])
    # A via point repeats the joining coordinate; keep arrays aligned.
    n = min(len(coords) - 1, len(seg_dist))
    return {
        "coords": coords[: n + 1],
        "seg_miles": [d / METERS_PER_MILE for d in seg_dist[:n]],
        "seg_hours": [t / 3600 * settings.TRUCK_SPEED_FACTOR for t in seg_dur[:n]],
        "distance_mi": raw["distance"] / METERS_PER_MILE,
        "duration_h": raw["duration"] / 3600 * settings.TRUCK_SPEED_FACTOR,
    }


def _overlap(a, b):
    """Share of route a's sampled points that lie within ~2 miles of route b."""
    sample_a = a["coords"][:: max(1, len(a["coords"]) // 60)]
    sample_b = b["coords"][:: max(1, len(b["coords"]) // 300)]
    close = 0
    for p in sample_a:
        if any(haversine_miles(p, q) < 2 for q in sample_b):
            close += 1
    return close / len(sample_a)


def _via_point(origin, dest, offset):
    """A point beside the midpoint, `offset` times the trip length to the left (+) or right (-)."""
    mid_lat = (origin["lat"] + dest["lat"]) / 2
    mid_lon = (origin["lon"] + dest["lon"]) / 2
    # Work in a locally flat frame (degrees of longitude shrink with latitude).
    k = math.cos(math.radians(mid_lat))
    dx = (dest["lon"] - origin["lon"]) * k
    dy = dest["lat"] - origin["lat"]
    return {"lat": mid_lat + dx * offset, "lon": mid_lon - dy * offset / k}


# Tried in order; short offsets usually find the parallel highway, wider ones
# help in mountains or sparse road networks.
OFFSETS = (0.12, -0.12, 0.25, -0.25, 0.4, -0.4)
MAX_DETOUR = 2.0  # preferred limit, as a multiple of the fastest route's time
HARD_LIMIT = 2.5  # used only when fewer than three options exist otherwise


def find_routes(origin, dest):
    routes = [_normalise(r) for r in _fetch([origin, dest], alternatives=True)]
    if not routes:
        return []
    fastest = routes[0]["duration_h"]

    if len(routes) < WANTED:
        pool = []
        for off in OFFSETS:
            for raw in _fetch([origin, _via_point(origin, dest, off), dest], alternatives=False)[:1]:
                cand = _normalise(raw)
                if cand["duration_h"] <= fastest * HARD_LIMIT:
                    pool.append(cand)
        pool.sort(key=lambda r: r["duration_h"])

        for limit in (MAX_DETOUR, HARD_LIMIT):
            for cand in pool:
                if len(routes) >= WANTED:
                    break
                if cand["duration_h"] > fastest * limit or any(cand is r for r in routes):
                    continue
                if all(_overlap(cand, r) < 0.7 for r in routes):
                    routes.append(cand)

    for r in routes:
        r["detour_ratio"] = round(r["duration_h"] / fastest, 2)
    return routes[:WANTED]
