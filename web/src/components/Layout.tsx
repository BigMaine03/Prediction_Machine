import { NavLink, Outlet } from 'react-router-dom'
import { api } from '../api'
import { useApi } from '../hooks/useApi'

const NAV = [
  { to: '/', label: 'Upcoming Card', end: true },
  { to: '/matchup', label: 'Head to Head' },
  { to: '/fighters', label: 'Fighters' },
  { to: '/track-record', label: 'Track Record' },
]

export function Layout() {
  const health = useApi(() => api.health(), [])

  return (
    <div className="app">
      <header className="topbar">
        <div className="topbar-inner">
          <NavLink to="/" className="brand" aria-label="Prediction Machine home">
            <span className="brand-mark" aria-hidden />
            Prediction Machine
          </NavLink>
          <nav aria-label="Main">
            {NAV.map((item) => (
              <NavLink key={item.to} to={item.to} end={item.end} className="navlink">
                {item.label}
              </NavLink>
            ))}
          </nav>
          <div className="topbar-end">
            {health.data?.mode === 'demo' && (
              <span className="tag tag-demo" title="The API is serving sample data (UFC_DEMO_MODE=1)">
                Demo
              </span>
            )}
          </div>
        </div>
      </header>
      <main className="content">
        <Outlet />
      </main>
      <footer className="footer">
        <div className="footer-inner">
          XGBoost models trained on UFCStats fight history. Predictions are for analysis only and are not betting
          advice.
        </div>
      </footer>
    </div>
  )
}
