import { useNavigate } from 'react-router-dom'
import { FighterSearch } from '../components/FighterSearch'

/** Search page: picking a fighter opens their profile. */
export function Fighters() {
  const navigate = useNavigate()
  return (
    <>
      <section className="page-head">
        <div>
          <p className="eyebrow">Fighters</p>
          <h1>Find a fighter</h1>
          <p className="muted">Career stats, physical attributes and recent fights from the database.</p>
        </div>
      </section>
      <div className="narrow">
        <FighterSearch
          label="Fighter name"
          value={null}
          onChange={(f) => f && navigate(`/fighters/${f.fighter_id}`)}
          placeholder="Start typing a name…"
        />
      </div>
    </>
  )
}
