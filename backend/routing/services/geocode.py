import hashlib

from django.conf import settings
from django.core.cache import cache

from .http import UpstreamError, get_json


def _label(props):
    parts = [props.get("name"), props.get("city"), props.get("state"), props.get("country")]
    seen, out = set(), []
    for p in parts:
        if p and p not in seen:
            seen.add(p)
            out.append(p)
    return ", ".join(out)


def search(query, limit=5):
    """Free-text place search. Returns [{label, lat, lon}]."""
    query = (query or "").strip()
    if len(query) < 2:
        return []
    key = "geo:" + hashlib.sha1(f"{query.lower()}|{limit}".encode()).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return cached

    data = get_json(
        f"{settings.PHOTON_URL}/api/",
        {"q": query, "limit": limit, "lang": "en"},
    )
    results, labels = [], set()
    for f in data.get("features", []):
        lon, lat = f["geometry"]["coordinates"]
        label = _label(f.get("properties", {}))
        # Photon often returns the same city as a node, a relation and a boundary.
        if label in labels:
            continue
        labels.add(label)
        results.append({"label": label, "lat": lat, "lon": lon})
    cache.set(key, results, 60 * 60 * 24)
    return results


def resolve(place):
    """Accept either {"lat", "lon", "label"} or a plain string."""
    if isinstance(place, dict) and "lat" in place and "lon" in place:
        return {
            "label": place.get("label") or f"{place['lat']:.4f}, {place['lon']:.4f}",
            "lat": float(place["lat"]),
            "lon": float(place["lon"]),
        }
    hits = search(str(place), limit=1)
    if not hits:
        raise UpstreamError(f"Could not find a location for '{place}'")
    return hits[0]
