import { useEffect, useRef, useState } from 'react'
import { api } from '../lib/api'
import type { Place } from '../lib/types'

type Props = {
  id: string
  label: string
  value: Place | null
  onChange: (place: Place | null) => void
  placeholder?: string
}

export default function PlaceInput({ id, label, value, onChange, placeholder }: Props) {
  const [text, setText] = useState(value?.label ?? '')
  const [options, setOptions] = useState<Place[]>([])
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const skipSearch = useRef(false)

  useEffect(() => {
    if (skipSearch.current) {
      skipSearch.current = false
      return
    }
    const q = text.trim()
    if (q.length < 3 || q === value?.label) return
    const ctrl = new AbortController()
    const timer = setTimeout(() => {
      api
        .geocode(q, ctrl.signal)
        .then((res) => {
          setOptions(res)
          setActive(0)
          setOpen(true)
        })
        .catch(() => {})
    }, 300)
    return () => {
      clearTimeout(timer)
      ctrl.abort()
    }
  }, [text, value])

  function pick(place: Place) {
    skipSearch.current = true
    setText(place.label)
    setOpen(false)
    onChange(place)
  }

  function onKeyDown(e: React.KeyboardEvent) {
    if (!open || !options.length) return
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setActive((i) => (i + 1) % options.length)
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setActive((i) => (i - 1 + options.length) % options.length)
    } else if (e.key === 'Enter') {
      e.preventDefault()
      pick(options[active])
    } else if (e.key === 'Escape') {
      setOpen(false)
    }
  }

  return (
    <div className="field place">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        value={text}
        placeholder={placeholder}
        autoComplete="off"
        role="combobox"
        aria-expanded={open}
        aria-controls={`${id}-list`}
        onChange={(e) => {
          setText(e.target.value)
          if (e.target.value.trim().length < 3) setOptions([])
          if (value) onChange(null)
        }}
        onKeyDown={onKeyDown}
        onFocus={() => options.length && setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
      />
      {open && options.length > 0 && (
        <ul id={`${id}-list`} className="suggestions" role="listbox">
          {options.map((o, i) => (
            <li
              key={`${o.lat},${o.lon}`}
              role="option"
              aria-selected={i === active}
              className={i === active ? 'active' : ''}
              onMouseDown={() => pick(o)}
            >
              {o.label}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
