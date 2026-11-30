import { useRef, useState } from 'react'
import { api } from '../api'
import { BoutCard } from '../components/BoutCard'
import { ErrorBox, Loading } from '../components/Status'
import { useApi } from '../hooks/useApi'
import { useHealth } from '../hooks/useHealth'

export function UpcomingCard() {
  const { hosted } = useHealth()
  const events = useApi(() => api.upcomingEvents(), [])
  const [index, setIndex] = useState(0)
  const [refreshKey, setRefreshKey] = useState(0)
  // Set only when the Refresh button is clicked, so switching events still uses the API's cache.
  const forceRefresh = useRef(false)
  const card = useApi(() => {
    const refresh = forceRefresh.current
    forceRefresh.current = false
    return api.cardPredictions(index, refresh)
  }, [index, refreshKey])

  const highConf = card.data?.bouts.filter((b) => b.is_high_conf).length ?? 0

  return (
    <>
      <section className="page-head">
        <div>
          <p className="eyebrow">Upcoming card</p>
          <h1>{card.data?.event.headline ?? 'Next UFC event'}</h1>
          {card.data && (
            <p className="muted">{[card.data.event.date, card.data.event.location].filter(Boolean).join(' · ')}</p>
          )}
        </div>

        <div className="controls">
          {events.data && events.data.length > 1 && (
            <label className="select-wrap">
              <span className="sr-only">Choose event</span>
              <select className="input" value={index} onChange={(e) => setIndex(Number(e.target.value))}>
                {events.data.map((ev) => (
                  <option key={ev.index} value={ev.index}>
                    {ev.date ? `${ev.date} · ` : ''}
                    {ev.headline}
                  </option>
                ))}
              </select>
            </label>
          )}
          {!hosted && (
            <button
              className="btn btn-secondary"
              onClick={() => {
                forceRefresh.current = true
                setRefreshKey((k) => k + 1)
              }}
              disabled={card.loading}
              title="Re-scrape the card and re-run the models"
            >
              Refresh
            </button>
          )}
        </div>
      </section>

      {card.loading && (
        <Loading
          message={
            hosted
              ? 'Loading predictions…'
              : 'Running the models on every bout. The first load can take up to a minute.'
          }
        />
      )}
      {card.error && <ErrorBox message={card.error} onRetry={card.reload} />}

      {card.data && !card.loading && (
        <>
          <div className="kpis">
            <div className="kpi">
              <span className="kpi-value">{card.data.bouts.length}</span>
              <span className="kpi-label">Bouts</span>
            </div>
            <div className="kpi">
              <span className="kpi-value">{highConf}</span>
              <span className="kpi-label">High-confidence picks</span>
            </div>
            <p className="kpi-note">
              Updated{' '}
              {new Date(card.data.generated_at).toLocaleString([], {
                month: 'short',
                day: 'numeric',
                hour: 'numeric',
                minute: '2-digit',
              })}
            </p>
          </div>
          <div className="bout-grid">
            {card.data.bouts.map((bout) => (
              <BoutCard key={`${bout.fighter_a_name}-${bout.fighter_b_name}`} bout={bout} />
            ))}
          </div>
        </>
      )}
    </>
  )
}
