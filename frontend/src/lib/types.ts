export type Place = { label: string; lat: number; lon: number }

export type RiskLabel = 'Low' | 'Moderate' | 'High' | 'Severe' | 'No Travel'

export type Checkpoint = {
  lat: number
  lon: number
  mile: number
  hours: number
  eta: string
  weather: { wind_mph: number | null; rain_in_hr: number | null; snow_in_hr: number | null }
  risk: number | null
  risk_label: RiskLabel | 'No data'
  reason: string
}

export type RouteOption = {
  id: number
  name: string
  rank: number
  recommended: boolean
  why?: string
  distance_mi: number
  detour_ratio: number
  duration_h: number
  arrival: string
  miles_by_risk: Record<RiskLabel, number>
  avg_risk: number
  max_risk: number
  checkpoints: Checkpoint[]
  geometry: [number, number][]
}

export type PlanResponse = {
  origin: Place
  destination: Place
  departure: string
  load_lb: number
  interval_mi: number
  routes: RouteOption[]
  recommended: number
}

export type Heatmap = {
  points: [number, number][]
  times: string[]
  frames: number[][]
  rows: number
  cols: number
  bounds: [[number, number], [number, number]]
}

export type PlanRequest = {
  origin: Place | string
  destination: Place | string
  departure: string
  load_lb: number
  interval_mi: 10 | 25 | 50
}
