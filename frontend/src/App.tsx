import { useMemo, useState } from 'react'
import CheckpointTable from './components/CheckpointTable'
import MapView from './components/MapView'
import RouteList from './components/RouteList'
import TripForm from './components/TripForm'
import { api } from './lib/api'
import { RISK_COLORS, RISK_LEVELS, formatTime } from './lib/risk'
import type { Heatmap, PlanRequest, PlanResponse, RouteOption } from './lib/types'

const HOURS = 48

function corridorBounds(plan: PlanResponse): [[number, number], [number, number]] {
  const pts = plan.routes.flatMap((r) => r.geometry)
  const lats = pts.map((p) => p[0])
  const lons = pts.map((p) => p[1])
  return [
    [Math.min(...lats), Math.min(...lons)],
    [Math.max(...lats), Math.max(...lons)],
  ]
}

function hourStart(iso: string) {
  const d = new Date(iso)
  d.setUTCMinutes(0, 0, 0)
  return d
}

// Where the truck is on a route after `elapsed` hours, interpolated between checkpoints.
function positionAt(route: RouteOption, elapsed: number): [number, number] {
  const cps = route.checkpoints
  if (elapsed <= 0) return [cps[0].lat, cps[0].lon]
  for (let i = 1; i < cps.length; i++) {
    const a = cps[i - 1]
    const b = cps[i]
    if (elapsed <= b.hours) {
      const t = (elapsed - a.hours) / (b.hours - a.hours || 1)
      return [a.lat + (b.lat - a.lat) * t, a.lon + (b.lon - a.lon) * t]
    }
  }
  const last = cps[cps.length - 1]
  return [last.lat, last.lon]
}

export default function App() {
  const [plan, setPlan] = useState<PlanResponse | null>(null)
  const [selected, setSelected] = useState(0)
  const [heatmap, setHeatmap] = useState<Heatmap | null>(null)
  const [hour, setHour] = useState(0)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function runPlan(req: PlanRequest) {
    setLoading(true)
    setError('')
    setHeatmap(null)
    try {
      const result = await api.plan(req)
      setPlan(result)
      setSelected(result.recommended)
      setHour(0)
      // The heatmap is secondary, so load it after the routes are on screen.
      api
        .heatmap(corridorBounds(result), hourStart(result.departure).toISOString())
        .then(setHeatmap)
        .catch((e: Error) => setError(`Heatmap unavailable: ${e.message}`))
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setLoading(false)
    }
  }

  const route = plan?.routes.find((r) => r.id === selected) ?? null
  const sliderTime = useMemo(
    () => (plan ? new Date(hourStart(plan.departure).getTime() + hour * 3_600_000) : null),
    [plan, hour],
  )

  const truckAt = useMemo(() => {
    if (!plan || !route || !sliderTime) return null
    const elapsed = (sliderTime.getTime() - new Date(plan.departure).getTime()) / 3_600_000
    return positionAt(route, elapsed)
  }, [plan, route, sliderTime])

  return (
    <div className="app">
      <aside className="panel">
        <header>
          <h1>Weather-Aware Truck Routing</h1>
          <p className="muted">Compare routes by forecast weather at the time you'll actually be there.</p>
        </header>
        <TripForm loading={loading} onSubmit={runPlan} />
        {error && <p className="banner error">{error}</p>}
        {plan && (
          <>
            <h2>Routes</h2>
            <RouteList routes={plan.routes} selected={selected} onSelect={setSelected} />
            {route && <CheckpointTable route={route} />}
          </>
        )}
        <footer className="muted small">
          Routing: OSRM · Weather: Open-Meteo · Geocoding: Photon
        </footer>
      </aside>

      <main className="map-wrap">
        <MapView
          plan={plan}
          selected={selected}
          onSelect={setSelected}
          heatmap={heatmap}
          hour={hour}
          truckAt={truckAt}
        />

        <div className="legend">
          {RISK_LEVELS.map((l) => (
            <span key={l}>
              <i style={{ background: RISK_COLORS[l] }} />
              {l}
            </span>
          ))}
        </div>

        {plan && (
          <div className="slider-card">
            <div className="slider-head">
              <span>Forecast +{hour}h</span>
              <strong>{sliderTime && formatTime(sliderTime.toISOString())}</strong>
              {!heatmap && <span className="muted small">loading heatmap…</span>}
            </div>
            <input
              type="range"
              min={0}
              max={HOURS - 1}
              value={hour}
              onChange={(e) => setHour(Number(e.target.value))}
              aria-label="Forecast hour"
            />
            <div className="slider-scale muted small">
              <span>Departure</span>
              <span>+24h</span>
              <span>+47h</span>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
