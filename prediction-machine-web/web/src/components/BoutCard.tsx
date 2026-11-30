import { Link } from 'react-router-dom'
import { clock, num } from '../format'
import type { BoutPrediction } from '../types'
import { WinProbBar } from './WinProbBar'

function FighterName({ name, id, corner }: { name: string; id: number | null; corner: 'a' | 'b' }) {
  const label = <span className={`corner-dot corner-${corner}`} aria-hidden />
  return id ? (
    <Link to={`/fighters/${id}`} className="fighter-name">
      {label}
      {name}
    </Link>
  ) : (
    <span className="fighter-name">
      {label}
      {name}
    </span>
  )
}

/** One stat, predicted for both fighters; the larger side is highlighted. */
function StatRow({ label, a, b, format }: {
  label: string
  a: number | null
  b: number | null
  format: (n: number | null) => string
}) {
  const leader = a != null && b != null && a !== b ? (a > b ? 'a' : 'b') : null
  return (
    <div className="statrow">
      <span className={leader === 'a' ? 'lead lead-a' : ''}>{format(a)}</span>
      <span className="statrow-label">{label}</span>
      <span className={leader === 'b' ? 'lead lead-b' : ''}>{format(b)}</span>
    </div>
  )
}

export function BoutCard({ bout }: { bout: BoutPrediction }) {
  const winner = bout.pick === 'A' ? bout.fighter_a_name : bout.pick === 'B' ? bout.fighter_b_name : null
  const winnerP = bout.pick === 'A' ? bout.p_a : bout.p_b

  return (
    <article className={`bout${bout.is_main ? ' bout-main' : ''}`}>
      <header className="bout-meta">
        {bout.is_main && <span className="tag tag-main">Main event</span>}
        {bout.is_title && <span className="tag tag-title">Title</span>}
        <span>{bout.weight_class ?? 'Catchweight'}</span>
        {bout.scheduled_rounds && <span>· {bout.scheduled_rounds} rounds</span>}
      </header>

      <div className="bout-names">
        <FighterName name={bout.fighter_a_name} id={bout.fighter_a_id} corner="a" />
        <span className="vs">vs</span>
        <FighterName name={bout.fighter_b_name} id={bout.fighter_b_id} corner="b" />
      </div>

      <WinProbBar pA={bout.p_a} />

      <p className="pick">
        {winner ? (
          <>
            Pick: <strong>{winner}</strong>
            {bout.is_high_conf && (
              <span className="tag tag-conf" title="Favorite is at 66% or higher">
                High confidence · {Math.round(winnerP * 100)}%
              </span>
            )}
          </>
        ) : (
          <>
            <strong>Toss-up.</strong> The model can’t separate these two.
          </>
        )}
      </p>

      <div className="stats" aria-label="Predicted fight stats">
        <StatRow label="Sig. strikes / min" a={bout.slpm_a} b={bout.slpm_b} format={(n) => num(n, 2)} />
        <StatRow label="Takedowns" a={bout.td_a} b={bout.td_b} format={(n) => num(n, 1)} />
        <StatRow label="Control time" a={bout.ctrl_a} b={bout.ctrl_b} format={clock} />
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
