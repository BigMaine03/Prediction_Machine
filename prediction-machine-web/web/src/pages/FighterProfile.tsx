import { Link, useParams } from 'react-router-dom'
import { api } from '../api'
import { ErrorBox, Loading } from '../components/Status'
import { height } from '../format'
import { useApi } from '../hooks/useApi'

/**
 * ─── YOUR TURN ────────────────────────────────────────────────────────────
 * The data loading, loading/error states, header and record are done.
 * The API already returns everything below in `data` (see FighterProfile in types.ts).
 *
 * TODO 1  Bio panel: age, height, reach, style, trains at, octagon debut.
 *         Tip: make a small <InfoItem label value /> component and map over a list.
 *         format.ts already has height() for 71 -> 5'11".
 *
 * TODO 2  Stats grid: strikes landed/absorbed per min, striking defense,
 *         takedown avg & defense, submission avg, avg fight time (use clock()).
 *         Defense numbers are 0–1 fractions, so use pct().
 *
 * TODO 3  Recent fights table: date, opponent (link to /fighters/:opponent_id),
 *         result (colour wins/losses with the .result-win / .result-loss classes),
 *         method, round, time.
 *
 * TODO 4 (stretch)  "Win methods" bar from ko_percent / dec_percent / sub_percent.
 *
 * Delete the <pre> debug block when you're done.
 * ───────────────────────────────────────────────────────────────────────────
 */
export function FighterProfile() {
  const id = Number(useParams().id)
  const { data, error, loading, reload } = useApi(() => api.fighter(id), [id])

  if (loading) return <Loading />
  if (error) return <ErrorBox message={error} onRetry={reload} />
  if (!data) return null

  const { record, bio } = data

  return (
    <>
      <p>
        <Link to="/fighters" className="muted">
          ← All fighters
        </Link>
      </p>
      <section className="page-head">
        <div>
          <p className="eyebrow">{bio.fighting_style ?? 'Fighter'}</p>
          <h1>{data.fighter_name}</h1>
          <p className="record">
            {record.wins}-{record.losses}
            {record.other > 0 && `-${record.other}`}
            <span className="muted"> UFC record (W-L{record.other > 0 ? '-D/NC' : ''})</span>
          </p>
        </div>
        <Link to="/matchup" className="btn btn-ghost">
          Compare in Head to head
        </Link>
      </section>

      <p className="muted">
        Height {height(bio.height)} · Reach {bio.reach ? `${bio.reach}"` : '—'}
      </p>

      {/* TODO 1–4 go here. */}

      <details className="debug">
        <summary>Raw API response (for building the TODOs)</summary>
        <pre>{JSON.stringify(data, null, 2)}</pre>
      </details>
    </>
  )
}
