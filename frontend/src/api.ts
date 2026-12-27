import type { Analytics, Classification, FoodSearch, HistoryPage, MealItem, MealObservation, MealResult, SavedMeal } from './types.ts'

export class ApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response
  try {
    response = await fetch('/api/v1' + path, { ...options, cache: 'no-store' })
  } catch {
    throw new Error('Cannot reach the local API. Check that the backend and frontend are running.')
  }
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null)
    const detail = body && typeof body === 'object' && 'detail' in body ? body.detail : null
    throw new ApiError(response.status, typeof detail === 'string' ? detail : 'Request failed (HTTP ' + response.status + '). Check your inputs and backend settings.')
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

const json = (data: unknown): RequestInit => ({
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data),
})

export const api = {
  health: () => request<{ status: string }>('/health'),
  classify: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<Classification>('/foods/classify?top_k=5', { method: 'POST', body: form })
  },
  analyze: (file: File, consent: boolean) => {
    if (!consent) throw new Error('Explicit external processing consent is required.')
    const form = new FormData()
    form.append('file', file)
    form.append('consent_to_external_processing', 'true')
    return request<MealObservation>('/foods/analyze', { method: 'POST', body: form })
  },
  search: (query: string) => request<FoodSearch>('/nutrition/search?' + new URLSearchParams({ q: query.trim(), limit: '10' })),
  calculate: (items: MealItem[]) => request<MealResult>('/nutrition/meal', json({ items })),
  save: (items: MealItem[], label: string, consent: boolean) => {
    if (!consent) throw new Error('Explicit local storage consent is required.')
    return request<SavedMeal>('/history/meals', json({ items, label, save_to_history: true }))
  },
  history: (offset = 0) => request<HistoryPage>('/history/meals?' + new URLSearchParams({ limit: '10', offset: String(offset) })),
  remove: (id: string) => request<void>('/history/meals/' + encodeURIComponent(id), { method: 'DELETE' }),
  analytics: (start: string, end: string) => request<Analytics>('/history/analytics?' + new URLSearchParams({ start_date: start, end_date: end })),
}
