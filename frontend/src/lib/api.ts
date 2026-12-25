import type { Heatmap, Place, PlanRequest, PlanResponse } from './types'

const BASE = (import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '') + '/api'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
  })
  const body = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(errorText(body) || `Request failed (${res.status})`)
  return body as T
}

// DRF errors come back as {"field": ["msg"]} or {"detail": "msg"}.
function errorText(body: unknown): string {
  if (!body || typeof body !== 'object') return ''
  return Object.entries(body as Record<string, unknown>)
    .map(([key, val]) => {
      const msg = Array.isArray(val) ? val.join(' ') : String(val)
      return key === 'detail' || key === 'non_field_errors' ? msg : `${key}: ${msg}`
    })
    .join(' · ')
}

export const api = {
  geocode: (q: string, signal?: AbortSignal) =>
    request<Place[]>(`/geocode/?q=${encodeURIComponent(q)}`, { signal }),

  plan: (body: PlanRequest) =>
    request<PlanResponse>('/plan/', { method: 'POST', body: JSON.stringify(body) }),

  heatmap: (bounds: [[number, number], [number, number]], start: string) => {
    const [[south, west], [north, east]] = bounds
    const q = new URLSearchParams({
      south: String(south),
      west: String(west),
      north: String(north),
      east: String(east),
      start,
    })
    return request<Heatmap>(`/heatmap/?${q}`)
  },
}
