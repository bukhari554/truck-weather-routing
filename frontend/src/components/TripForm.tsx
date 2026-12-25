import { useState } from 'react'
import type { Place, PlanRequest } from '../lib/types'
import PlaceInput from './PlaceInput'

function defaultDeparture() {
  const d = new Date(Date.now() + 60 * 60 * 1000)
  d.setMinutes(0, 0, 0)
  // datetime-local wants local time without a zone suffix.
  const off = d.getTimezoneOffset() * 60_000
  return new Date(d.getTime() - off).toISOString().slice(0, 16)
}

type Props = { loading: boolean; onSubmit: (req: PlanRequest) => void }

export default function TripForm({ loading, onSubmit }: Props) {
  const [origin, setOrigin] = useState<Place | null>(null)
  const [destination, setDestination] = useState<Place | null>(null)
  const [departure, setDeparture] = useState(defaultDeparture)
  const [load, setLoad] = useState('35000')
  const [interval, setInterval] = useState<10 | 25 | 50>(25)
  const [error, setError] = useState('')

  function submit(e: React.FormEvent) {
    e.preventDefault()
    const loadLb = Number(load)
    if (!origin || !destination) return setError('Pick an origin and a destination from the list.')
    if (!Number.isFinite(loadLb) || loadLb < 0) return setError('Load must be a positive number.')
    setError('')
    onSubmit({
      origin,
      destination,
      departure: new Date(departure).toISOString(),
      load_lb: loadLb,
      interval_mi: interval,
    })
  }

  return (
    <form className="trip-form" onSubmit={submit}>
      <PlaceInput id="origin" label="Origin" value={origin} onChange={setOrigin} placeholder="e.g. Dallas, TX" />
      <PlaceInput
        id="destination"
        label="Destination"
        value={destination}
        onChange={setDestination}
        placeholder="e.g. Denver, CO"
      />
      <div className="row">
        <div className="field">
          <label htmlFor="departure">Departure</label>
          <input
            id="departure"
            type="datetime-local"
            value={departure}
            onChange={(e) => setDeparture(e.target.value)}
            required
          />
        </div>
        <div className="field">
          <label htmlFor="load">Load (lb)</label>
          <input
            id="load"
            type="number"
            min={0}
            max={200000}
            step={500}
            value={load}
            onChange={(e) => setLoad(e.target.value)}
            required
          />
        </div>
      </div>
      <div className="field">
        <span className="label">Weather checkpoint every</span>
        <div className="segmented" role="radiogroup" aria-label="Checkpoint interval">
          {([10, 25, 50] as const).map((mi) => (
            <button
              key={mi}
              type="button"
              role="radio"
              aria-checked={interval === mi}
              className={interval === mi ? 'on' : ''}
              onClick={() => setInterval(mi)}
            >
              {mi} mi
            </button>
          ))}
        </div>
      </div>
      {error && <p className="form-error">{error}</p>}
      <button className="primary" type="submit" disabled={loading}>
        {loading ? 'Checking routes and weather…' : 'Find safest route'}
      </button>
    </form>
  )
}
