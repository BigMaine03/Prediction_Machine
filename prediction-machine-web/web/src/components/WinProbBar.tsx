import { pct } from '../format'

/** Split bar: red corner (fighter A) on the left, blue corner (fighter B) on the right. */
export function WinProbBar({ pA }: { pA: number }) {
  const a = Math.min(Math.max(pA, 0), 1)
  return (
    <div className="probbar" aria-label={`Win probability: ${pct(a)} to ${pct(1 - a)}`}>
      <div className="probbar-a" style={{ width: `${a * 100}%` }}>
        <span>{pct(a)}</span>
      </div>
      <div className="probbar-b" style={{ width: `${(1 - a) * 100}%` }}>
        <span>{pct(1 - a)}</span>
      </div>
      <div className="probbar-mid" aria-hidden />
    </div>
  )
}
