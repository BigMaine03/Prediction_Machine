import { useState } from 'react'
import { api } from '../api'
import { ErrorBox, Loading } from '../components/Status'
import { pct } from '../format'
import { useApi } from '../hooks/useApi'
import { useHealth } from '../hooks/useHealth'
import type { Ledger, LedgerPick } from '../types'

/**
 * ─── YOUR TURN ────────────────────────────────────────────────────────────
 * Done: summary tiles, "Check for results" button, and the 66%+ ledger table.
 *
 * TODO 1  An "All picks" table below the 66%+ one, using the same <PickRow />.
 *         Add filters above it: All / Hits / Misses / Pending (useState + .filter()).
 *
 * TODO 2 (stretch)  Accuracy by confidence bucket (50–55%, 55–60%, 60–66%, 66%+).
 *         Group scored picks by max(p_a, p_b) and compute hits / total per bucket.
 *         If the model is well calibrated, higher buckets should hit more often.
 *         That's a great thing to talk about in an interview.
 * ───────────────────────────────────────────────────────────────────────────
 */

type Outcome = 'hit' | 'miss' | 'pending' | 'void'

export function outcomeOf(p: LedgerPick): Outcome {
  if (p.pick_correct === true) return 'hit'
  if (p.pick_correct === false) return 'miss'
  if (p.outcome_type === 'draw' || p.outcome_type === 'no_contest') return 'void'
  return 'pending'
}

const OUTCOME_LABEL: Record<Outcome, string> = {
  hit: '✓ Hit',
  miss: '✗ Miss',
  pending: 'Pending',
  void: 'Void',
}

function PickRow({ p }: { p: LedgerPick }) {
  const outcome = outcomeOf(p)
  const pickName = p.pick === 'A' ? p.fighter_a_name : p.pick === 'B' ? p.fighter_b_name : 'Toss-up'
  const pickP = p.pick === 'A' ? p.p_a : p.p_b
  return (
    <tr>
      <td className="nowrap">
        {p.event_date
          ? new Date(p.event_date + 'T12:00:00').toLocaleDateString([], {
              month: 'short',
              day: 'numeric',
              year: 'numeric',
            })
          : '—'}
      </td>
      <td>
        {p.fighter_a_name} <span className="muted">vs</span> {p.fighter_b_name}
        {p.event_headline && <div className="cell-sub">{p.event_headline}</div>}
      </td>
      <td className="strong">{pickName}</td>
      <td className="num">{pct(pickP)}</td>
      <td className={`outcome outcome-${outcome}`}>{OUTCOME_LABEL[outcome]}</td>
    </tr>
  )
}

export function TrackRecord() {
  const { hosted } = useHealth()
  const ledger = useApi(() => api.ledger(500), [])
  const [fresh, setFresh] = useState<Ledger | null>(null) // set after "Check for results"
  const [checking, setChecking] = useState(false)
  const [checkError, setCheckError] = useState<string | null>(null)
  const [checkMessage, setCheckMessage] = useState<string | null>(null)

  async function checkResults() {
    setChecking(true)
    setCheckError(null)
    setCheckMessage(null)
    const before = (fresh ?? ledger.data)?.summary
    try {
      const updated = await api.updateResults(500)
      setFresh(updated)
      const after = updated.summary
      const scored = before ? before.n_pending - after.n_pending : 0
      if (scored > 0) {
        const hits = after.n_correct - (before?.n_correct ?? 0)
        const misses = after.n_picks_scored - (before?.n_picks_scored ?? 0) - hits
        setCheckMessage(
          `Scored ${scored} pick${scored === 1 ? '' : 's'}: ${hits} hit${hits === 1 ? '' : 's'}, ${misses} miss${misses === 1 ? '' : 'es'}.`,
        )
      } else if (after.n_pending > 0) {
        setCheckMessage(
          `No new results yet. ${after.n_pending} pick${after.n_pending === 1 ? ' is' : 's are'} still waiting on fights that haven’t happened or haven’t been posted to UFCStats.`,
        )
      } else {
        setCheckMessage('Everything is scored. Nothing pending.')
      }
    } catch (err) {
      setCheckError((err as Error).message)
    } finally {
      setChecking(false)
    }
  }

  const data = fresh ?? ledger.data
  if (ledger.loading && !data) return <Loading message="Loading the ledger…" />
  if (ledger.error && !data) return <ErrorBox message={ledger.error} onRetry={ledger.reload} />
  if (!data) return null

  const s = data.summary
  const highConf = data.picks.filter((p) => p.is_high_conf)
  const counts = highConf.reduce((acc, p) => ({ ...acc, [outcomeOf(p)]: acc[outcomeOf(p)] + 1 }), {
    hit: 0,
    miss: 0,
    pending: 0,
    void: 0,
  } as Record<Outcome, number>)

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
        <div className="controls">
          {hosted ? (
            <p className="muted small">Results are checked automatically every day.</p>
          ) : (
            <button
              className="btn btn-secondary"
              onClick={checkResults}
              disabled={checking}
              title="Fetch results of finished cards from UFCStats and score pending picks"
            >
              {checking ? 'Checking UFCStats…' : 'Check for results'}
            </button>
          )}
        </div>
      </section>

      {checking && (
        <Loading message="Fetching finished cards from UFCStats and scoring picks. This can take a minute." />
      )}
      {checkError && <ErrorBox message={checkError} onRetry={checkResults} />}
      {checkMessage && !checking && <p className="check-message">{checkMessage}</p>}

      <div className="tiles">
        <div className="tile">
          <span className="tile-value">{pct(s.high_conf_accuracy)}</span>
          <span className="tile-label">
            66%+ picks · {s.n_high_correct}/{s.n_high_scored}
          </span>
        </div>
        <div className="tile">
          <span className="tile-value">{pct(s.accuracy)}</span>
          <span className="tile-label">
            All picks · {s.n_correct}/{s.n_picks_scored}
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

      <section className="panel">
        <div className="panel-head">
          <div>
            <h2>High-confidence ledger</h2>
            <p className="muted">Every pick the model made at 66% or higher, hit or miss.</p>
          </div>
          <p className="panel-counts">
            <span className="outcome-hit">{counts.hit} hits</span>
            <span className="outcome-miss">{counts.miss} misses</span>
            <span className="muted">{counts.pending} pending</span>
          </p>
        </div>
        {highConf.length === 0 ? (
          <p className="muted empty">
            No 66%+ picks yet. Open the Upcoming Card page before an event to log its predictions.
          </p>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Fight</th>
                  <th>Pick</th>
                  <th className="num">Confidence</th>
                  <th>Result</th>
                </tr>
              </thead>
              <tbody>
                {highConf.map((p, i) => (
                  <PickRow key={`${p.event_date}-${p.fighter_a_name}-${p.fighter_b_name}-${i}`} p={p} />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* TODO 1–2 go here. */}
    </>
  )
}
