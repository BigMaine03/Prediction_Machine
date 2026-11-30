import { api } from '../api'
import { ErrorBox, Loading } from '../components/Status'
import { pct } from '../format'
import { useApi } from '../hooks/useApi'

/**
 * ─── YOUR TURN ────────────────────────────────────────────────────────────
 * This page shows how the model has done on real fights, using the card_picks
 * ledger. It's the page that proves the project works, so it's worth polishing.
 * The summary tiles are done.
 *
 * TODO 1  Picks table from `data.picks`: date, event, matchup, the pick and its %,
 *         and the outcome. Show ✓ / ✗ for pick_correct, "Pending" when null
 *         and winner_side is null, and "Void" for draws/no contests.
 *
 * TODO 2  Filters above the table: All / Scored / Pending, and a
 *         "High confidence only" checkbox. Keep them in useState and filter
 *         the array before rendering. No new API call needed.
 *
 * TODO 3 (stretch)  Accuracy by confidence bucket (50–55%, 55–60%, 60–66%, 66%+).
 *         Group the scored picks by max(p_a, p_b) and compute correct / total.
 *         If the model is calibrated, higher buckets should hit more often.
 *         That's a great thing to talk about in an interview.
 * ───────────────────────────────────────────────────────────────────────────
 */
export function TrackRecord() {
  const { data, error, loading, reload } = useApi(() => api.ledger(200), [])

  if (loading) return <Loading message="Scoring finished fights and loading the ledger…" />
  if (error) return <ErrorBox message={error} onRetry={reload} />
  if (!data) return null

  const s = data.summary

  return (
    <>
      <section className="page-head">
        <div>
          <p className="eyebrow">Track record</p>
          <h1>How the picks have held up</h1>
          <p className="muted">
            Every card prediction is logged before the fights and scored after. Toss-ups, draws and no contests don’t
            count.
          </p>
        </div>
      </section>

      <div className="tiles">
        <div className="tile">
          <span className="tile-value">{pct(s.accuracy)}</span>
          <span className="tile-label">
            Overall accuracy · {s.n_correct}/{s.n_picks_scored}
          </span>
        </div>
        <div className="tile">
          <span className="tile-value">{pct(s.high_conf_accuracy)}</span>
          <span className="tile-label">
            66%+ picks · {s.n_high_correct}/{s.n_high_scored}
          </span>
        </div>
        <div className="tile">
          <span className="tile-value">{s.n_pending}</span>
          <span className="tile-label">Waiting on results</span>
        </div>
        <div className="tile">
          <span className="tile-value">{s.n_logged}</span>
          <span className="tile-label">Bouts logged</span>
        </div>
      </div>

      {/* TODO 1–3 go here. data.picks has {data.picks.length} rows. */}
    </>
  )
}
