import { useState } from 'react'
import { api } from '../api'
import { BoutCard } from '../components/BoutCard'
import { FighterSearch } from '../components/FighterSearch'
import { ErrorBox, Loading } from '../components/Status'
import type { BoutPrediction, FighterHit } from '../types'

export function HeadToHead() {
  const [a, setA] = useState<FighterHit | null>(null)
  const [b, setB] = useState<FighterHit | null>(null)
  const [rounds, setRounds] = useState<3 | 5>(3)
  const [result, setResult] = useState<BoutPrediction | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  const sameFighter = a && b && a.fighter_id === b.fighter_id
  const canPredict = a && b && !sameFighter && !loading

  async function predict(e: React.FormEvent) {
    e.preventDefault()
    if (!a || !b) return
    setLoading(true)
    setError(null)
    setResult(null)
    try {
      setResult(await api.predictMatchup({ fighter_a_id: a.fighter_id, fighter_b_id: b.fighter_id, rounds }))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setLoading(false)
    }
  }

  function swap() {
    setA(b)
    setB(a)
    setResult(null)
  }

  return (
    <>
      <section className="page-head">
        <div>
          <p className="eyebrow">Head to head</p>
          <h1>Pick any two fighters</h1>
          <p className="lede">
            The model scores the matchup as if it happened today, using each fighter’s full history up to now.
          </p>
        </div>
      </section>

      <form className="matchup-form" onSubmit={predict}>
        <FighterSearch label="Red corner" corner="a" value={a} onChange={(f) => { setA(f); setResult(null) }} />
        <button type="button" className="btn btn-icon swap" onClick={swap} aria-label="Swap corners" title="Swap corners">
          ⇄
        </button>
        <FighterSearch label="Blue corner" corner="b" value={b} onChange={(f) => { setB(f); setResult(null) }} />

        <fieldset className="rounds">
          <legend className="search-label">Rounds</legend>
          <div className="segmented" role="radiogroup">
            {([3, 5] as const).map((r) => (
              <label key={r} className={`segment${rounds === r ? ' segment-on' : ''}`}>
                <input type="radio" name="rounds" value={r} checked={rounds === r} onChange={() => setRounds(r)} />
                {r}
              </label>
            ))}
          </div>
        </fieldset>

        <button className="btn btn-primary" type="submit" disabled={!canPredict}>
          {loading ? 'Predicting…' : 'Predict'}
        </button>
      </form>
      {sameFighter && <p className="note">Pick two different fighters.</p>}

      {loading && <Loading message="Building features for both fighters and running the models…" />}
      {error && <ErrorBox message={error} />}
      {result && (
        <div className="bout-grid bout-grid-single">
          <BoutCard bout={result} />
        </div>
      )}
    </>
  )
}
