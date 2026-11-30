# Prediction Machine: Web App Guide

The web app has two parts:

```
Browser (React, web/)  ──/api/...──▶  FastAPI (api/)  ──▶  PostgreSQL + Models/artifacts/*.joblib
```

- **`api/`** is a thin layer over code you already wrote. It calls `predict_event()`, `update_ledger()`,
  `ledger_summary()` and runs SQL on your tables. It doesn't reimplement any model logic.
- **`web/`** is a React + TypeScript single-page app built with Vite.

---

## 1. Run it

### Backend
From the repo root:

```bash
pip install -r requirements-api.txt

# Demo mode: fake fighters, no database needed. Start here.
UFC_DEMO_MODE=1 uvicorn api.main:app --reload

# Live mode: your Postgres + saved models
UFC_DATABASE_URL="postgresql://Manas@localhost:5432/manas_ufc_pred_machine" uvicorn api.main:app --reload
```

Open **http://localhost:8000/docs**. FastAPI generates interactive docs from `api/schemas.py`,
so you can try every endpoint in the browser.

> ⚠️ The GitHub repo's `Scraper/` folder is empty, but `predict_card.py` imports
> `Scraper.scrape_upcoming`. Your local copy has it, so live mode works on your machine.
> Commit the scraper so the repo runs for anyone else (and so recruiters can see it).

### Frontend
```bash
cd web
npm install
npm run dev        # http://localhost:5173
```

Vite forwards every `/api/...` request to port 8000 (see `web/vite.config.ts`), so run both at once.

---

## 2. How the code is organised

### Backend (`api/`)
| File | What it does |
|---|---|
| `main.py` | Routes. Each endpoint is ~3 lines: validate input, call the service, return a schema. |
| `schemas.py` | Pydantic models = the API contract. FastAPI validates responses against them. |
| `live_service.py` | Real implementation: SQL queries + your model code. Caches card predictions (they're slow). |
| `demo_service.py` | Same methods, fake data. Swapped in by `UFC_DEMO_MODE=1`. |
| `config.py` | Environment variables. |

| Endpoint | Used by |
|---|---|
| `GET /api/events/upcoming` | Upcoming card (event dropdown) |
| `GET /api/events/upcoming/{index}/predictions?refresh=` | Upcoming card. Also logs picks to `card_picks`, same as the CLI. |
| `POST /api/predict/matchup` | Head to head. **Not** logged to the ledger. |
| `GET /api/fighters?q=` | Fighter search box |
| `GET /api/fighters/{id}` | Fighter profile: bio, career stats, W-L, last 15 fights |
| `GET /api/ledger` | Track record: summary + recent picks (scores pending picks first) |

### Frontend (`web/src/`)
| Path | What it does |
|---|---|
| `api.ts` | Every backend call, typed. Pages never call `fetch` directly. |
| `types.ts` | TypeScript copies of `schemas.py`. |
| `hooks/useApi.ts` | Gives every page the same `loading / error / data` handling. |
| `components/BoutCard.tsx` | Prediction card (used on two pages). |
| `components/FighterSearch.tsx` | Type-ahead with debounce, request cancelling, keyboard support. |
| `pages/UpcomingCard.tsx` | ✅ Done |
| `pages/HeadToHead.tsx` | ✅ Done |
| `pages/Fighters.tsx` | ✅ Done (search → profile) |
| `pages/FighterProfile.tsx` | 🛠️ **Your turn.** TODOs in the file |
| `pages/TrackRecord.tsx` | 🛠️ **Your turn.** TODOs in the file |

---

## 3. Your tasks (in order)

1. **Run demo mode and click through every page.** Then open `/docs` and call each endpoint by hand.
2. **Read `HeadToHead.tsx` top to bottom.** It's the clearest example of state, a form, an API call,
   and loading/error handling. Everything you build follows the same pattern.
3. **`FighterProfile.tsx` TODOs 1–3** (bio panel, stats grid, fight history table). Data is already
   loaded. Use the `<details>` raw-JSON block to see the fields. Classes you can reuse: `.tiles`, `.tile`,
   `.table`, `.result-win`, `.result-loss`.
4. **`TrackRecord.tsx` TODOs 1–2** (picks table + filters).
5. **Stretch:** accuracy-by-confidence buckets (TrackRecord TODO 3), win-method bar (Profile TODO 4).
6. **Switch to live mode** against your real database and fix anything your real data exposes
   (missing bios, odd weight-class strings, etc.).

---

## 4. Ideas for later

- **Deploy it:** API on Render or Railway with a managed Postgres, frontend on Vercel or Netlify (`VITE_API_URL`).
  Deploy demo mode first so the link always works.
- **Precompute cards:** a nightly job that runs predictions and stores them, so the page loads instantly.
- **Tests:** `pytest` + FastAPI's `TestClient` against demo mode is a 20-minute win.
- **Charts:** a calibration plot on the Track record page (predicted % vs actual win rate).

---

## 5. Interview questions to be ready for

- *Why FastAPI between React and the database?* The models are Python. The browser should never
  hold DB credentials. And the API contract (`schemas.py`) lets the frontend and backend change independently.
- *Why is the card cached?* Each card rebuilds pre-fight features from all history, which is slow. Results are
  cached per event for 30 minutes, and a lock stops two requests from running the same card twice.
- *Why plain `def` endpoints, not `async def`?* psycopg2 and model inference block. FastAPI runs sync
  endpoints in a thread pool, so they don't freeze the event loop.
- *How do you avoid leakage when predicting?* (From your `predict_card.py`) A dummy fight is appended at the event
  date, so features are computed strictly from fights *before* it.
- *Why average the two corner orientations?* The model sees each bout as A-vs-B and B-vs-A, and `p_a` is the
  average, so the prediction doesn't depend on which corner a fighter is listed in.
- *What does the search box do on each keystroke?* It debounces for 250 ms, cancels the previous request with
  AbortController, and supports keyboard navigation and ARIA combobox roles.
