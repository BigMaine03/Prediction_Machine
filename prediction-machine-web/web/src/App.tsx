import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { FighterProfile } from './pages/FighterProfile'
import { Fighters } from './pages/Fighters'
import { HeadToHead } from './pages/HeadToHead'
import { TrackRecord } from './pages/TrackRecord'
import { UpcomingCard } from './pages/UpcomingCard'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<UpcomingCard />} />
          <Route path="matchup" element={<HeadToHead />} />
          <Route path="fighters" element={<Fighters />} />
          <Route path="fighters/:id" element={<FighterProfile />} />
          <Route path="track-record" element={<TrackRecord />} />
          <Route
            path="*"
            element={
              <p>
                Page not found. <Link to="/">Back to the card</Link>
              </p>
            }
          />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
