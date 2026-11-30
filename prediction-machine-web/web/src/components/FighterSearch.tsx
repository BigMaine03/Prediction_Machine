import { useEffect, useId, useRef, useState } from 'react'
import { api } from '../api'
import type { FighterHit } from '../types'

interface Props {
  label: string
  value: FighterHit | null
  onChange: (fighter: FighterHit | null) => void
  corner?: 'a' | 'b'
  placeholder?: string
}

/**
 * Type-ahead fighter picker.
 * - Waits 250 ms after the last keystroke before calling the API (debounce).
 * - Cancels the previous request when a new one starts (AbortController),
 *   so an old, slow response can't overwrite newer results.
 * - Arrow keys + Enter + Escape work, and screen readers get combobox roles.
 */
export function FighterSearch({ label, value, onChange, corner, placeholder = 'Search fighters…' }: Props) {
  const [query, setQuery] = useState(value?.fighter_name ?? '')
  const [hits, setHits] = useState<FighterHit[]>([])
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const listId = useId()
  const inputId = useId()
  const wrapRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    setQuery(value?.fighter_name ?? '')
  }, [value])

  useEffect(() => {
    const q = query.trim()
    if (q.length < 2 || q === value?.fighter_name) {
      setHits([])
      return
    }
    const controller = new AbortController()
    const timer = setTimeout(() => {
      api
        .searchFighters(q, 8, controller.signal)
        .then((results) => {
          setHits(results)
          setActive(0)
          setOpen(true)
        })
        .catch(() => setHits([]))
    }, 250)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [query, value])

  // Close the dropdown when clicking anywhere else on the page.
  useEffect(() => {
    const close = (e: MouseEvent) => {
      if (!wrapRef.current?.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  const choose = (hit: FighterHit) => {
    onChange(hit)
    setQuery(hit.fighter_name)
    setOpen(false)
  }

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (!open || hits.length === 0) return
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setActive((i) => (i + 1) % hits.length)
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setActive((i) => (i - 1 + hits.length) % hits.length)
    } else if (e.key === 'Enter') {
      e.preventDefault()
      choose(hits[active])
    } else if (e.key === 'Escape') {
      setOpen(false)
    }
  }

  return (
    <div className="search" ref={wrapRef}>
      <label htmlFor={inputId} className="search-label">
        {corner && <span className={`corner-dot corner-${corner}`} aria-hidden />}
        {label}
      </label>
      <input
        id={inputId}
        className="input"
        role="combobox"
        aria-expanded={open}
        aria-controls={listId}
        aria-autocomplete="list"
        autoComplete="off"
        value={query}
        placeholder={placeholder}
        onChange={(e) => {
          setQuery(e.target.value)
          if (value) onChange(null) // typing again clears the old selection
        }}
        onFocus={() => hits.length && setOpen(true)}
        onKeyDown={onKeyDown}
      />
      {open && hits.length > 0 && (
        <ul id={listId} role="listbox" className="search-list">
          {hits.map((hit, i) => (
            <li
              key={hit.fighter_id}
              role="option"
              aria-selected={i === active}
              className={i === active ? 'active' : ''}
              onMouseEnter={() => setActive(i)}
              onMouseDown={(e) => {
                e.preventDefault() // keep focus in the input
                choose(hit)
              }}
            >
              {hit.fighter_name}
            </li>
          ))}
        </ul>
      )}
      {open && hits.length === 0 && query.trim().length >= 2 && query !== value?.fighter_name && (
        <div className="search-list search-empty">No fighters match “{query.trim()}”.</div>
      )}
    </div>
  )
}
