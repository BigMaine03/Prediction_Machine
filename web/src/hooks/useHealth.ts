import { useEffect, useState } from 'react'
import { api } from '../api'
import type { Health } from '../types'

// One /api/health request shared by every component on the page.
let pending: Promise<Health> | null = null

function loadHealth() {
  if (!pending) {
    pending = api.health().catch((err) => {
      pending = null // allow a retry on the next render
      throw err
    })
  }
  return pending
}

/** Server mode (live / demo / hosted). `waking` turns true if the server is slow to answer. */
export function useHealth() {
  const [health, setHealth] = useState<Health | null>(null)
  const [waking, setWaking] = useState(false)

  useEffect(() => {
    let active = true
    // Free hosting puts the API to sleep when idle; the first request then takes ~1 minute.
    const timer = setTimeout(() => active && setWaking(true), 4000)
    loadHealth()
      .then((h) => active && setHealth(h))
      .catch(() => undefined)
      .finally(() => {
        clearTimeout(timer)
        if (active) setWaking(false)
      })
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [])

  return { health, hosted: health?.mode === 'hosted', waking }
}
