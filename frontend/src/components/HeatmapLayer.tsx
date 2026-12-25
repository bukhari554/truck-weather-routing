import { useMemo } from 'react'
import { ImageOverlay } from 'react-leaflet'
import { heatColor } from '../lib/risk'
import type { Heatmap } from '../lib/types'

const SCALE = 10 // output pixels per grid cell

// Bilinear upsampling of one forecast frame into a PNG data URL. The grid is
// stored south-to-north, while image rows run top (north) to bottom.
function renderFrame(frame: number[], rows: number, cols: number): string {
  const w = cols * SCALE
  const h = rows * SCALE
  const canvas = document.createElement('canvas')
  canvas.width = w
  canvas.height = h
  const ctx = canvas.getContext('2d')!
  const img = ctx.createImageData(w, h)
  const at = (r: number, c: number) =>
    frame[Math.min(rows - 1, Math.max(0, r)) * cols + Math.min(cols - 1, Math.max(0, c))]

  for (let y = 0; y < h; y++) {
    const gy = (h - 1 - y) / SCALE - 0.5
    const r0 = Math.floor(gy)
    const ty = gy - r0
    for (let x = 0; x < w; x++) {
      const gx = x / SCALE - 0.5
      const c0 = Math.floor(gx)
      const tx = gx - c0
      const v =
        at(r0, c0) * (1 - tx) * (1 - ty) +
        at(r0, c0 + 1) * tx * (1 - ty) +
        at(r0 + 1, c0) * (1 - tx) * ty +
        at(r0 + 1, c0 + 1) * tx * ty
      const [cr, cg, cb, ca] = heatColor(v)
      const i = (y * w + x) * 4
      img.data[i] = cr
      img.data[i + 1] = cg
      img.data[i + 2] = cb
      img.data[i + 3] = ca
    }
  }
  ctx.putImageData(img, 0, 0)
  return canvas.toDataURL('image/png')
}

export default function HeatmapLayer({ data, hour }: { data: Heatmap; hour: number }) {
  // Pre-render every hour once so moving the slider only swaps an image.
  const frames = useMemo(
    () => data.frames.map((f) => renderFrame(f, data.rows, data.cols)),
    [data],
  )
  return <ImageOverlay url={frames[hour] ?? frames[0]} bounds={data.bounds} opacity={0.75} zIndex={250} />
}
