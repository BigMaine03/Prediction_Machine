import { NavLink, Outlet } from 'react-router-dom'
import { useHealth } from '../hooks/useHealth'

const NAV = [
  { to: '/', label: 'Upcoming Card', end: true },
  { to: '/matchup', label: 'Head to Head' },
  { to: '/fighters', label: 'Fighters' },
  { to: '/track-record', label: 'Track Record' },
]

export function Layout() {
  const { health, waking } = useHealth()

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
            {health?.mode === 'demo' && (
              <span className="tag tag-demo" title="The API is serving sample data (UFC_DEMO_MODE=1)">
                Demo
              </span>
            )}
          </div>
        </div>
      </header>
      {waking && (
        <div className="waking" role="status">
          <span className="spinner" aria-hidden />
          Waking up the server. Free hosting sleeps when nobody’s visited for a while, so this takes about a
          minute.
        </div>
      )}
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
