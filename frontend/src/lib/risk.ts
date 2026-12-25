import type { RiskLabel } from './types'

export const RISK_LEVELS: RiskLabel[] = ['Low', 'Moderate', 'High', 'Severe', 'No Travel']

export const RISK_COLORS: Record<string, string> = {
  Low: '#2e9e5b',
  Moderate: '#e3b505',
  High: '#f07c22',
  Severe: '#d7263d',
  'No Travel': '#5b0f8a',
  'No data': '#8a8f98',
}

export const ROUTE_COLORS = ['#2563eb', '#0f9d8a', '#9b51e0']

// Heatmap ramp for a 0..1 score: invisible while conditions stay Low, purple near No Travel.
const STOPS: [number, [number, number, number, number]][] = [
  [0.0, [46, 158, 91, 0]],
  [0.35, [46, 158, 91, 0]],
  [0.45, [227, 181, 5, 110]],
  [0.64, [240, 124, 34, 165]],
  [0.82, [215, 38, 61, 190]],
  [1.0, [91, 15, 138, 215]],
]

export function heatColor(v: number): [number, number, number, number] {
  const x = Math.max(0, Math.min(1, v))
  for (let i = 1; i < STOPS.length; i++) {
    const [p1, c1] = STOPS[i]
    if (x <= p1) {
      const [p0, c0] = STOPS[i - 1]
      const t = (x - p0) / (p1 - p0)
      return c0.map((c, k) => Math.round(c + (c1[k] - c) * t)) as [number, number, number, number]
    }
  }
  return STOPS[STOPS.length - 1][1]
}

export function formatDuration(hours: number) {
  const h = Math.floor(hours)
  const m = Math.round((hours - h) * 60)
  return m === 60 ? `${h + 1}h 0m` : `${h}h ${m}m`
}

export function formatTime(iso: string) {
  return new Date(iso).toLocaleString(undefined, {
    weekday: 'short',
    hour: 'numeric',
    minute: '2-digit',
  })
}
