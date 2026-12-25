from datetime import timedelta

from . import geocode, routes, weather
from .geo import interpolate
from .risk import Risk, assess, heat_score

MAX_POLYLINE_POINTS = 1500


def sample_checkpoints(route, interval_mi):
    """Points every `interval_mi` miles along the route, plus start and finish.

    Each checkpoint carries the cumulative miles and driving hours to reach it,
    interpolated inside the OSRM segment it falls in.
    """
    coords, seg_mi, seg_h = route["coords"], route["seg_miles"], route["seg_hours"]
    checkpoints = [{"lat": coords[0][0], "lon": coords[0][1], "mile": 0.0, "hours": 0.0}]
    next_mark = interval_mi
    miles = hours = 0.0

    for i, (d, t) in enumerate(zip(seg_mi, seg_h)):
        while d > 0 and miles + d >= next_mark:
            frac = (next_mark - miles) / d
            lat, lon = interpolate(coords[i], coords[i + 1], frac)
            checkpoints.append(
                {"lat": lat, "lon": lon, "mile": next_mark, "hours": hours + t * frac}
            )
            next_mark += interval_mi
        miles += d
        hours += t

    end = coords[-1]
    if miles - checkpoints[-1]["mile"] > 0.5:
        checkpoints.append({"lat": end[0], "lon": end[1], "mile": miles, "hours": hours})
    return checkpoints


def _thin(coords):
    step = max(1, len(coords) // MAX_POLYLINE_POINTS)
    pts = coords[::step]
    if pts[-1] != coords[-1]:
        pts.append(coords[-1])
    return [[round(lat, 5), round(lon, 5)] for lat, lon in pts]


def _score_route(route, interval_mi, departure, forecast, load_lb):
    cps = sample_checkpoints(route, interval_mi)
    for cp in cps:
        eta = departure + timedelta(hours=cp["hours"])
        wx = weather.at(forecast, (cp["lat"], cp["lon"]), eta)
        if wx is None:
            result, wx = None, {"wind_mph": None, "rain_in_hr": None, "snow_in_hr": None}
        else:
            result = assess(wx["wind_mph"], wx["rain_in_hr"], wx["snow_in_hr"], load_lb)
        cp.update(
            eta=eta.isoformat(),
            weather=wx,
            risk=int(result.risk) if result else None,
            risk_label=result.risk.label if result else "No data",
            reason=result.reason if result else "Forecast unavailable",
        )

    # Each stretch between two checkpoints takes the worse of its two ends,
    # so a dangerous checkpoint counts against the miles on both sides of it.
    miles_by_risk = {r.label: 0.0 for r in Risk}
    weighted = total = 0.0
    for a, b in zip(cps, cps[1:]):
        levels = [x["risk"] for x in (a, b) if x["risk"] is not None]
        if not levels:
            continue
        level = Risk(max(levels))
        span = b["mile"] - a["mile"]
        miles_by_risk[level.label] += span
        weighted += level * span
        total += span

    avg = weighted / total if total else 0.0
    arrival = departure + timedelta(hours=route["duration_h"])
    return {
        "distance_mi": round(route["distance_mi"], 1),
        "detour_ratio": route.get("detour_ratio", 1.0),
        "duration_h": round(route["duration_h"], 2),
        "arrival": arrival.isoformat(),
        "miles_by_risk": {k: round(v, 1) for k, v in miles_by_risk.items()},
        "avg_risk": round(avg, 3),
        "max_risk": max((c["risk"] for c in cps if c["risk"] is not None), default=0),
        "checkpoints": cps,
        "geometry": _thin(route["coords"]),
    }


def _rank_key(r):
    m = r["miles_by_risk"]
    return (
        m["No Travel"] > 0,
        round(m["Severe"], 1),
        round(m["High"], 1),
        round(r["avg_risk"], 2),
        r["duration_h"],
    )


def _explain(best, runner_up):
    if runner_up is None:
        return "Only one route was available."
    b, o = best["miles_by_risk"], runner_up["miles_by_risk"]
    if o["No Travel"] > 0 and b["No Travel"] == 0:
        return f"Avoids No Travel conditions found on {runner_up['name']}."
    if b["Severe"] < o["Severe"]:
        return f"{o['Severe'] - b['Severe']:.0f} fewer severe-risk miles than {runner_up['name']}."
    if b["High"] < o["High"]:
        return f"{o['High'] - b['High']:.0f} fewer high-risk miles than {runner_up['name']}."
    if best["avg_risk"] < runner_up["avg_risk"]:
        return f"Lower average weather risk than {runner_up['name']}."
    diff = (runner_up["duration_h"] - best["duration_h"]) * 60
    if diff >= 1:
        return f"Same weather risk, {diff:.0f} min faster than {runner_up['name']}."
    return "Weather risk and travel time are about equal; picked the shortest."


def plan_trip(origin, destination, departure, load_lb, interval_mi):
    start = geocode.resolve(origin)
    end = geocode.resolve(destination)
    options = routes.find_routes(start, end)
    if not options:
        return {"origin": start, "destination": end, "routes": [], "recommended": None}

    longest = max(r["duration_h"] for r in options)
    all_points = []
    for r in options:
        all_points += [(c["lat"], c["lon"]) for c in sample_checkpoints(r, interval_mi)]
    forecast = weather.hourly(all_points, departure, departure + timedelta(hours=longest + 1))

    scored = []
    for i, r in enumerate(options):
        s = _score_route(r, interval_mi, departure, forecast, load_lb)
        s["id"] = i
        s["name"] = f"Route {chr(65 + i)}"
        scored.append(s)

    ranking = sorted(scored, key=_rank_key)
    best = ranking[0]
    best["recommended"] = True
    best["why"] = _explain(best, ranking[1] if len(ranking) > 1 else None)
    for rank, r in enumerate(ranking, start=1):
        r["rank"] = rank
        r.setdefault("recommended", False)

    return {
        "origin": start,
        "destination": end,
        "departure": departure.isoformat(),
        "load_lb": load_lb,
        "interval_mi": interval_mi,
        "routes": scored,
        "recommended": best["id"],
    }


def corridor_heatmap(south, west, north, east, start, hours=48, max_points=144):
    """Grid of points over the trip corridor with a risk score for each hour."""
    pad = 0.4
    south, west, north, east = south - pad, west - pad, north + pad, east + pad
    height, width = north - south, east - west
    # Keep cells roughly square while staying under max_points.
    ratio = max(width, 1e-6) / max(height, 1e-6)
    rows = max(3, int(round((max_points / ratio) ** 0.5)))
    cols = max(3, min(max_points // rows, int(round(rows * ratio))))
    points = [
        (south + height * (i + 0.5) / rows, west + width * (j + 0.5) / cols)
        for i in range(rows)
        for j in range(cols)
    ]

    end = start + timedelta(hours=hours - 1)
    forecast = weather.hourly(points, start, end)
    times, frames = [], []
    for h in range(hours):
        t = start + timedelta(hours=h)
        times.append(t.isoformat())
        frame = []
        for p in points:
            wx = weather.at(forecast, p, t)
            frame.append(
                heat_score(wx["wind_mph"], wx["rain_in_hr"], wx["snow_in_hr"]) if wx else 0
            )
        frames.append(frame)

    return {
        "points": [[round(a, 3), round(b, 3)] for a, b in points],
        "times": times,
        "frames": frames,
        "rows": rows,
        "cols": cols,
        "bounds": [[round(south, 3), round(west, 3)], [round(north, 3), round(east, 3)]],
    }
