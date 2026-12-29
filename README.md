# Weather-Aware Truck Routing

A React + Django app that helps a truck driver pick the safest route between two places. It
compares three route options using the hourly weather forecast **at the time the truck is expected
to reach each checkpoint**, applies the wind/rain/snow and load rules, and recommends a route.

**Live demo:** https://truck-weather-routing-amber.vercel.app · **Walkthrough:** _add Loom link_

## Features

- Origin/destination search with autocomplete, departure time, load weight, checkpoint interval (10 / 25 / 50 mi)
- Three route options for every trip
- Weather sampled at each checkpoint using that checkpoint's ETA
- Per-checkpoint risk (Low → No Travel), with the reason (e.g. "Wind 47 mph with 36,000 lb load")
- Recommendation that follows the brief's priority order, with a one-line explanation
- Map with all routes, risk-coloured checkpoints (click for weather and ETA), and a checkpoint table
- Weather heatmap over the trip corridor with a 0–47 h forecast slider; a truck marker shows where
  the selected route puts you at the slider's time

## Running locally

Requirements: Python 3.12+, Node 20+. No API keys are needed.

```bash
# Backend (http://localhost:8000)
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py test routing
python manage.py runserver

# Frontend (http://localhost:5173), in a second terminal
cd frontend
npm install
npm run dev
```

The frontend reads `VITE_API_URL` from `frontend/.env.development` (default `http://localhost:8000`).

## Deployment

**Vercel (used for the live demo):** `vercel.json` builds the React app as static files and runs
Django as a Python serverless function (`api/index.py`). Import the repo in Vercel; no settings or
environment variables are required.

**Docker:** the `Dockerfile` builds the React app and serves it from Django (WhiteNoise), so the whole app runs
as one service. Any Docker host works (Render, Railway, Fly.io, Dokploy).

| Variable | Example |
| --- | --- |
| `DJANGO_SECRET_KEY` | a long random string |
| `DJANGO_ALLOWED_HOSTS` | `my-app.onrender.com` |
| `DJANGO_DEBUG` | `0` (set by the Dockerfile) |
| `PORT` | provided by the host, defaults to 8000 |

## How it works

```
React (Vite, Leaflet)            Django REST API                 External services
─────────────────────            ───────────────                 ─────────────────
TripForm ── POST /api/plan ───▶  planner.plan_trip               Photon   (geocoding)
                                   ├─ geocode.resolve ─────────▶  OSRM     (routes)
                                   ├─ routes.find_routes ──────▶  Open-Meteo (hourly forecast)
                                   ├─ sample_checkpoints
                                   ├─ weather.hourly (batched)
                                   ├─ risk.assess per checkpoint
                                   └─ rank + explain
Slider ── GET /api/heatmap ───▶  planner.corridor_heatmap
```

### Routes

OSRM's public server returns up to three alternatives but often only one or two. When it returns
fewer than three, extra candidates are requested through a via point placed to the left or right
of the trip's midpoint (12%, 25% and 40% of the trip length). Candidates that mostly overlap an
existing route are dropped, and the fastest remaining ones are kept. Detours up to 2× the fastest
time are preferred; up to 2.5× is allowed only to reach three options, and such routes get a
"Long detour" badge.

OSRM uses a car profile, so durations are multiplied by `TRUCK_SPEED_FACTOR` (1.15) to approximate
truck speeds.

### Checkpoints and ETA

Each OSRM route comes with per-segment distance and duration. Checkpoints are placed every N miles
by walking those segments and interpolating inside the segment where the mark falls. That gives
each checkpoint its cumulative driving time, so `ETA = departure + time to reach it`. The start
and the destination are always included.

### Weather

Open-Meteo hourly forecast: `wind_speed_10m` (mph), `rain + showers` (in/hr), `snowfall` (in/hr).
Up to 50 locations are fetched per request, and the checkpoint's ETA is rounded to the nearest
forecast hour. Points are snapped to a 0.1° grid (about 7 miles, close to the model resolution) so
that nearby checkpoints and repeated searches share cached results.

### Risk rules

Implemented in `backend/routing/services/risk.py` and covered by unit tests at every threshold
boundary.

| Condition | Low | Moderate | High | Severe | No Travel |
| --- | --- | --- | --- | --- | --- |
| Wind | <25 mph | 25–34 | 35–44 | 45–54 | ≥55 mph |
| Rain | <0.10 in/hr | 0.10–0.25 | 0.25–0.50 | 0.50–1.00 | >1.00 |
| Snow | <0.5 in/hr | 0.5–1.0 | 1.0–2.0 | 2.0–3.0 | >3.0 |

Each condition is classified separately and the worst one wins. Load rules can only raise the result:

- wind ≥ 55 mph → No Travel for any load
- 45–54 mph and load > 30,000 lb → No Travel
- 35–44 mph and load > 40,000 lb → at least Severe

Where the brief's ranges share a boundary (e.g. rain 0.25), the value goes to the higher band.

### Risk miles and recommendation

The stretch between two consecutive checkpoints takes the worse risk of its two ends; this is
conservative, so one dangerous checkpoint counts against the miles on both sides of it. From these
stretches each route gets miles per risk level and a distance-weighted average risk (Low = 0 …
No Travel = 4).

Routes are ranked by:

1. any No Travel miles (such routes always rank last)
2. fewest Severe miles
3. fewest High miles
4. lowest average risk
5. shortest travel time

The recommended route shows a short reason comparing it with the runner-up.

### Heatmap

`/api/heatmap` builds a grid of up to ~144 points over the corridor's bounding box (plus padding)
and returns a 0–1 score for each point and hour, for 48 hours. The score is how close the worst
condition is to its No Travel threshold. The browser pre-renders all 48 frames once, using
bilinear interpolation into small images, so moving the slider only swaps an image overlay. This
keeps the slider smooth even on slow devices. Calm areas are transparent, so only weather that
matters is drawn.

## Project layout

```
backend/
  config/                Django settings and URLs (also serves the built frontend)
  routing/
    services/
      risk.py            thresholds, load rules, heatmap score
      routes.py          OSRM routes and the via-point fallback
      weather.py         Open-Meteo batching, caching, ETA lookup
      geocode.py         Photon search
      planner.py         checkpoints, scoring, ranking, heatmap grid
    serializers.py       request validation
    views.py             /api/plan, /api/heatmap, /api/geocode, /api/health
    tests/               risk and planner unit tests
frontend/
  src/
    components/          TripForm, PlaceInput, MapView, HeatmapLayer, RouteList, CheckpointTable
    lib/                 API client, types, colours and formatting
Dockerfile
```

## Development notes

AI coding tools were used during development. I reviewed all of the code, tested it and can explain
every part of it.

## Limitations and possible next steps

- OSRM's public demo server is rate-limited and has no truck profile (height, weight or hazmat
  restrictions). For production I'd use a truck-aware router such as GraphHopper, HERE or
  OpenRouteService HGV.
- The via-point fallback can occasionally produce an unusual detour in sparse road networks.
- Open-Meteo gives forecasts, not road conditions (closures, chain controls, ice).
- The cache is in-memory per process; Redis would share it between workers.
- The heatmap uses wind speed, not gusts, to match the risk table.
