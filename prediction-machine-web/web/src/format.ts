// Small display helpers shared across pages.

export const pct = (p: number | null | undefined, digits = 1) =>
  p == null ? '—' : `${(p * 100).toFixed(digits)}%`

export const num = (n: number | null | undefined, digits = 1) =>
  n == null ? '—' : n.toFixed(digits)

/** 95 -> "1:35" */
export const clock = (seconds: number | null | undefined) => {
  if (seconds == null) return '—'
  const s = Math.max(0, Math.round(seconds))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

/** 71 -> 5'11" */
export const height = (inches: number | null | undefined) =>
  inches == null ? '—' : `${Math.floor(inches / 12)}'${Math.round(inches % 12)}"`

export const lastName = (name: string) => name.trim().split(/\s+/).slice(-1)[0]
