import { RISK_COLORS, formatTime } from '../lib/risk'
import type { RouteOption } from '../lib/types'

export default function CheckpointTable({ route }: { route: RouteOption }) {
  return (
    <details className="cp-table">
      <summary>
        {route.name} checkpoints ({route.checkpoints.length})
      </summary>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Mile</th>
              <th>ETA</th>
              <th>Wind</th>
              <th>Rain</th>
              <th>Snow</th>
              <th>Risk</th>
            </tr>
          </thead>
          <tbody>
            {route.checkpoints.map((cp, i) => (
              <tr key={i} title={cp.reason}>
                <td>{cp.mile.toFixed(0)}</td>
                <td>{formatTime(cp.eta)}</td>
                <td>{cp.weather.wind_mph ?? '–'}</td>
                <td>{cp.weather.rain_in_hr ?? '–'}</td>
                <td>{cp.weather.snow_in_hr ?? '–'}</td>
                <td>
                  <span className="dot" style={{ background: RISK_COLORS[cp.risk_label] }} />
                  {cp.risk_label}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">Wind in mph, rain and snow in inches per hour.</p>
    </details>
  )
}
