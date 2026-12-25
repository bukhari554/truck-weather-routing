import { RISK_COLORS, RISK_LEVELS, ROUTE_COLORS, formatDuration, formatTime } from '../lib/risk'
import type { RouteOption } from '../lib/types'

type Props = {
  routes: RouteOption[]
  selected: number
  onSelect: (id: number) => void
}

function RiskBar({ route }: { route: RouteOption }) {
  const total = Object.values(route.miles_by_risk).reduce((a, b) => a + b, 0) || 1
  return (
    <div className="risk-bar" aria-label="Miles by risk level">
      {RISK_LEVELS.map((lvl) => {
        const mi = route.miles_by_risk[lvl]
        if (!mi) return null
        return (
          <span
            key={lvl}
            style={{ width: `${(mi / total) * 100}%`, background: RISK_COLORS[lvl] }}
            title={`${lvl}: ${mi.toFixed(0)} mi`}
          />
        )
      })}
    </div>
  )
}

export default function RouteList({ routes, selected, onSelect }: Props) {
  const ordered = [...routes].sort((a, b) => a.rank - b.rank)
  return (
    <div className="route-list">
      {ordered.map((r) => {
        const risky = RISK_LEVELS.slice(1).filter((l) => r.miles_by_risk[l] > 0)
        return (
          <button
            key={r.id}
            className={`route-card ${selected === r.id ? 'selected' : ''}`}
            onClick={() => onSelect(r.id)}
            style={{ borderLeftColor: ROUTE_COLORS[r.id % ROUTE_COLORS.length] }}
          >
            <div className="route-head">
              <strong>{r.name}</strong>
              {r.recommended && <span className="badge">Recommended</span>}
              {r.detour_ratio >= 1.5 && (
                <span className="badge warn" title="Generated through a via point; much longer than the fastest route">
                  Long detour
                </span>
              )}
              <span className="rank">#{r.rank}</span>
            </div>
            <div className="route-stats">
              <span>{r.distance_mi.toFixed(0)} mi</span>
              <span>{formatDuration(r.duration_h)}</span>
              <span>Arrive {formatTime(r.arrival)}</span>
            </div>
            <RiskBar route={r} />
            <div className="route-risk">
              {risky.length === 0
                ? 'Low risk the whole way'
                : risky.map((l) => (
                    <span key={l} style={{ color: RISK_COLORS[l] }}>
                      {l}: {r.miles_by_risk[l].toFixed(0)} mi
                    </span>
                  ))}
            </div>
            {r.why && <p className="why">{r.why}</p>}
          </button>
        )
      })}
    </div>
  )
}
