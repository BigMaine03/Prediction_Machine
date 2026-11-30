import { Link } from 'react-router-dom'
import { clock, num, pct } from '../format'
import type { BoutPrediction } from '../types'
import { WinProbBar } from './WinProbBar'

/** One side of the matchup: name on top, win probability underneath. */
function Corner({ name, id, p, corner, favored }: {
  name: string
  id: number | null
  p: number
  corner: 'a' | 'b'
  favored: boolean
}) {
  return (
    <div className={`corner corner-side-${corner}`}>
      <span className="corner-label">
        <span className={`corner-dot corner-${corner}`} aria-hidden />
        {id ? (
          <Link to={`/fighters/${id}`} className="fighter-name">
            {name}
          </Link>
        ) : (
          <span className="fighter-name">{name}</span>
        )}
      </span>
      <span className={`corner-pct${favored ? ` corner-pct-${corner}` : ''}`}>{pct(p)}</span>
    </div>
  )
}

/** One stat, predicted for both fighters; the larger side is emphasised. */
function StatRow({ label, a, b, format }: {
  label: string
  a: number | null
  b: number | null
  format: (n: number | null) => string
}) {
  const leader = a != null && b != null && a !== b ? (a > b ? 'a' : 'b') : null
  return (
    <div className="statrow">
      <span className={leader === 'a' ? 'lead' : ''}>{format(a)}</span>
      <span className="statrow-label">{label}</span>
      <span className={leader === 'b' ? 'lead' : ''}>{format(b)}</span>
    </div>
  )
}

export function BoutCard({ bout }: { bout: BoutPrediction }) {
  const winner = bout.pick === 'A' ? bout.fighter_a_name : bout.pick === 'B' ? bout.fighter_b_name : null

  return (
    <article className={`bout${bout.is_main ? ' bout-main' : ''}`}>
      <header className="bout-meta">
        {bout.is_main && <span className="tag tag-main">Main Event</span>}
        {bout.is_title && <span className="tag tag-title">Title Fight</span>}
        <span>
          {bout.weight_class ?? 'Catchweight'}
          {bout.scheduled_rounds ? ` · ${bout.scheduled_rounds} rounds` : ''}
        </span>
      </header>

      <div className="matchup">
        <Corner name={bout.fighter_a_name} id={bout.fighter_a_id} p={bout.p_a} corner="a" favored={bout.pick === 'A'} />
        <span className="vs">vs</span>
        <Corner name={bout.fighter_b_name} id={bout.fighter_b_id} p={bout.p_b} corner="b" favored={bout.pick === 'B'} />
      </div>

      <WinProbBar pA={bout.p_a} />

      <p className="pick">
        {winner ? (
          <>
            <span className="pick-label">Model pick</span>
            <span className="pick-name">{winner}</span>
            {bout.is_high_conf && (
              <span className="tag tag-conf" title="Favorite is at 66% or higher">
                High confidence
              </span>
            )}
          </>
        ) : (
          <>
            <span className="pick-label">Model pick</span>
            <span className="pick-name">Toss-up</span>
          </>
        )}
      </p>

      <div className="stats" aria-label="Predicted fight stats">
        <StatRow label="Strikes / min" a={bout.slpm_a} b={bout.slpm_b} format={(n) => num(n, 2)} />
        <StatRow label="Takedowns" a={bout.td_a} b={bout.td_b} format={(n) => num(n, 1)} />
        <StatRow label="Control" a={bout.ctrl_a} b={bout.ctrl_b} format={clock} />
      </div>

      {(bout.a_missing || bout.b_missing) && (
        <p className="note">
          {[bout.a_missing && bout.fighter_a_name, bout.b_missing && bout.fighter_b_name]
            .filter(Boolean)
            .join(' and ')}{' '}
          {bout.a_missing && bout.b_missing ? 'are' : 'is'} not in the database yet, so the model used
          debut-fighter features.
        </p>
      )}
    </article>
  )
}
