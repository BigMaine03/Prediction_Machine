import { NavLink, Outlet } from 'react-router-dom'
import { api } from '../api'
import { useApi } from '../hooks/useApi'

const NAV = [
  { to: '/', label: 'Upcoming card', end: true },
  { to: '/matchup', label: 'Head to head' },
  { to: '/fighters', label: 'Fighters' },
  { to: '/track-record', label: 'Track record' },
]

export function Layout() {
  const health = useApi(() => api.health(), [])

  return (
    <div className="app">
      <header className="topbar">
        <NavLink to="/" className="brand">
          <span className="brand-mark" aria-hidden>
            PM
          </span>
          Prediction Machine
        </NavLink>
        <nav aria-label="Main">
          {NAV.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.end} className="navlink">
              {item.label}
            </NavLink>
          ))}
        </nav>
        {health.data?.mode === 'demo' && (
          <span className="tag tag-demo" title="The API is serving sample data (UFC_DEMO_MODE=1)">
            Demo data
          </span>
        )}
      </header>
      <main className="content">
        <Outlet />
      </main>
      <footer className="footer">
        XGBoost models trained on UFCStats fight history (2015–2024). Predictions only. Not betting advice.
      </footer>
    </div>
  )
}
