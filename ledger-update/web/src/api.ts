// One place for every call to the backend. Pages never call fetch() directly.
import type {
  BoutPrediction,
  CardPrediction,
  EventSummary,
  FighterHit,
  FighterProfile,
  Health,
  Ledger,
  MatchupRequest,
} from './types'

// Empty in development (Vite proxies /api). Set VITE_API_URL when the API lives elsewhere.
const BASE = import.meta.env.VITE_API_URL ?? ''

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(BASE + path, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...init?.headers },
    })
  } catch {
    throw new ApiError(0, 'Cannot reach the API. Is the FastAPI server running on port 8000?')
  }
  if (!res.ok) {
    // FastAPI puts error messages in { "detail": ... }
    const body = await res.json().catch(() => null)
    const detail = typeof body?.detail === 'string' ? body.detail : res.statusText
    throw new ApiError(res.status, detail)
  }
  return res.json() as Promise<T>
}

export const api = {
  health: () => request<Health>('/api/health'),

  upcomingEvents: () => request<EventSummary[]>('/api/events/upcoming'),

  cardPredictions: (index: number, refresh = false) =>
    request<CardPrediction>(`/api/events/upcoming/${index}/predictions${refresh ? '?refresh=true' : ''}`),

  predictMatchup: (body: MatchupRequest) =>
    request<BoutPrediction>('/api/predict/matchup', { method: 'POST', body: JSON.stringify(body) }),

  searchFighters: (q: string, limit = 8, signal?: AbortSignal) =>
    request<FighterHit[]>(`/api/fighters?q=${encodeURIComponent(q)}&limit=${limit}`, { signal }),

  fighter: (id: number) => request<FighterProfile>(`/api/fighters/${id}`),

  ledger: (limit = 100) => request<Ledger>(`/api/ledger?limit=${limit}`),

  updateResults: (limit = 100) => request<Ledger>(`/api/ledger/update?limit=${limit}`, { method: 'POST' }),
}
