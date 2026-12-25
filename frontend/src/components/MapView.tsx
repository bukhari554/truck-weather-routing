import { useEffect } from 'react'
import L from 'leaflet'
import { CircleMarker, MapContainer, Marker, Pane, Polyline, Popup, TileLayer, Tooltip, useMap } from 'react-leaflet'
import { RISK_COLORS, ROUTE_COLORS, formatTime } from '../lib/risk'
import type { Checkpoint, Heatmap, PlanResponse } from '../lib/types'
import HeatmapLayer from './HeatmapLayer'

type Props = {
  plan: PlanResponse | null
  selected: number
  onSelect: (id: number) => void
  heatmap: Heatmap | null
  hour: number
  truckAt: [number, number] | null
}

const truckIcon = L.divIcon({ className: 'truck-icon', html: '🚚', iconSize: [26, 26], iconAnchor: [13, 13] })

function FitToPlan({ plan }: { plan: PlanResponse | null }) {
  const map = useMap()
  useEffect(() => {
    if (!plan) return
    const pts = plan.routes.flatMap((r) => r.geometry)
    if (pts.length) map.fitBounds(L.latLngBounds(pts), { padding: [40, 40] })
  }, [plan, map])
  return null
}

function CheckpointPopup({ cp }: { cp: Checkpoint }) {
  const w = cp.weather
  return (
    <div className="cp-popup">
      <strong style={{ color: RISK_COLORS[cp.risk_label] }}>{cp.risk_label}</strong>
      <div>
        Mile {cp.mile.toFixed(0)} · ETA {formatTime(cp.eta)}
      </div>
      <div>
        Wind {w.wind_mph ?? '–'} mph · Rain {w.rain_in_hr ?? '–'} in/hr · Snow {w.snow_in_hr ?? '–'} in/hr
      </div>
      <div className="muted">{cp.reason}</div>
    </div>
  )
}

export default function MapView({ plan, selected, onSelect, heatmap, hour, truckAt }: Props) {
  const routes = plan ? [...plan.routes].sort((a, b) => (a.id === selected ? 1 : b.id === selected ? -1 : 0)) : []
  const active = plan?.routes.find((r) => r.id === selected)

  return (
    <MapContainer center={[39.5, -98.35]} zoom={4} preferCanvas className="map">
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        maxZoom={19}
        className="base-tiles"
      />
      <FitToPlan plan={plan} />
      {heatmap && <HeatmapLayer data={heatmap} hour={hour} />}

      {routes.map((r) => {
        const isSel = r.id === selected
        return (
          <Polyline
            key={r.id}
            positions={r.geometry}
            pathOptions={{
              color: ROUTE_COLORS[r.id % ROUTE_COLORS.length],
              weight: isSel ? 6 : 4,
              opacity: isSel ? 0.95 : 0.45,
            }}
            eventHandlers={{ click: () => onSelect(r.id) }}
          >
            <Tooltip sticky>
              {r.name}
              {r.recommended ? ' (recommended)' : ''}
            </Tooltip>
          </Polyline>
        )
      })}

      <Pane name="checkpoints" style={{ zIndex: 450 }}>
        {active?.checkpoints.map((cp, i) => (
          <CircleMarker
            key={`${active.id}-${i}`}
            center={[cp.lat, cp.lon]}
            radius={cp.risk && cp.risk >= 2 ? 7 : 5}
            pathOptions={{ color: '#fff', weight: 1.5, fillColor: RISK_COLORS[cp.risk_label], fillOpacity: 1 }}
          >
            <Popup>
              <CheckpointPopup cp={cp} />
            </Popup>
          </CircleMarker>
        ))}
      </Pane>

      {plan && (
        <>
          <CircleMarker center={[plan.origin.lat, plan.origin.lon]} radius={8} pathOptions={{ color: '#111', fillColor: '#fff', fillOpacity: 1, weight: 3 }}>
            <Tooltip>Start: {plan.origin.label}</Tooltip>
          </CircleMarker>
          <CircleMarker center={[plan.destination.lat, plan.destination.lon]} radius={8} pathOptions={{ color: '#fff', fillColor: '#111', fillOpacity: 1, weight: 3 }}>
            <Tooltip>Finish: {plan.destination.label}</Tooltip>
          </CircleMarker>
        </>
      )}
      {truckAt && <Marker position={truckAt} icon={truckIcon} interactive={false} />}
    </MapContainer>
  )
}
