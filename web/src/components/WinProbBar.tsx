import { pct } from '../format'

/** Slim split bar: red corner (fighter A) on the left, blue corner (fighter B) on the right. */
export function WinProbBar({ pA }: { pA: number }) {
  const a = Math.min(Math.max(pA, 0), 1)
  return (
    <div
      className="probbar"
      role="img"
      aria-label={`Win probability: red corner ${pct(a)}, blue corner ${pct(1 - a)}`}
    >
      <div className="probbar-a" style={{ flexGrow: a }} />
      <div className="probbar-b" style={{ flexGrow: 1 - a }} />
    </div>
  )
}
