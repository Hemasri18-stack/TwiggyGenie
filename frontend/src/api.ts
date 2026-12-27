import type { AgentTurn, Cart, Dish, Order, Page, Preview, Profile, Restaurant } from './types'

const base = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '')
export class ApiError extends Error {
  status?: number

  constructor(message: string, status?: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}
async function request<T>(path: string, options: RequestInit = {}, token?: string): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${base}${path}`, { ...options, headers: { ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...(token ? { Authorization: `Bearer ${token}` } : {}), ...options.headers } })
  } catch { throw new ApiError('Could not reach Twiggy Genie. Check the backend connection and try again.') }
  const body = await response.json().catch(() => null) as { error?: { detail?: unknown }; detail?: unknown } | null
  if (!response.ok) {
    const detail = body?.error?.detail ?? body?.detail
    const message = typeof detail === 'string' ? detail : response.status === 401 ? 'Your session expired. Sign in again.' : `Request failed (${response.status}).`
    throw new ApiError(message, response.status)
  }
  return body as T
}
const json = (method: string, body?: unknown): RequestInit => ({ method, ...(body === undefined ? {} : { body: JSON.stringify(body) }) })
export const api = {
  token: (profile: Profile) => request<{ token: string }>('/api/eval/token', json('POST', profile)),
  restaurants: (params: URLSearchParams) => request<Page<Restaurant>>(`/api/v1/restaurants?${params}`),
  menu: (id: string) => request<Dish[]>(`/api/v1/restaurants/${encodeURIComponent(id)}/menu`),
  cart: (token: string) => request<Cart>('/api/v1/cart', {}, token),
  add: (token: string, dish_id: string, quantity: number) => request<Cart>('/api/v1/cart/items', json('POST', { dish_id, quantity }), token),
  update: (token: string, id: string, quantity: number) => request<Cart>(`/api/v1/cart/items/${encodeURIComponent(id)}`, json('PATCH', { quantity }), token),
  remove: (token: string, id: string) => request<Cart>(`/api/v1/cart/items/${encodeURIComponent(id)}`, json('DELETE'), token),
  preview: (token: string, delivery?: { lat: number; lng: number }) => request<Preview>('/api/v1/orders/preview', json('POST', delivery), token),
  agentSession: (token: string) => request<{ session_id: string }>('/api/v1/agent/sessions', json('POST'), token),
  agentMessage: (token: string, sessionId: string, message: string) => request<AgentTurn>(`/api/v1/agent/sessions/${encodeURIComponent(sessionId)}/messages`, json('POST', { message }), token),
  agentConfirm: (token: string, sessionId: string, confirmationId: string) => request<AgentTurn>(`/api/v1/agent/sessions/${encodeURIComponent(sessionId)}/confirm`, json('POST', { confirmation_id: confirmationId }), token),
  orders: (token: string) => request<Order[]>('/api/v1/orders', {}, token),
  track: (token: string, id: string) => request<Order>(`/api/v1/orders/${encodeURIComponent(id)}`, {}, token),
  cancel: (token: string, id: string) => request<Order>(`/api/v1/orders/${encodeURIComponent(id)}/cancel`, json('POST'), token),
}
