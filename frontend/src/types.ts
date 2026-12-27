export type Diet = 'veg' | 'jain' | 'eggetarian' | 'nonveg'
export interface Profile { diet: Diet; allergens: string[]; city: string; budget: number }
export interface Restaurant { id: string; name: string; city: string; cuisine: string; description: string; lat: number; lng: number; rating: number; open_hours: string; is_open: boolean; price_band: number }
export interface Dish { id: string; restaurant_id: string; name: string; veg_type: 'veg' | 'egg' | 'nonveg'; jain_friendly: boolean; spice_level: number; allergens: string[] | null; price: string; prep_minutes: number; rating: number }
export interface Page<T> { items: T[]; total: number; limit: number; offset: number }
export interface CartLine { dish_id: string; name: string; quantity: number; unit_price: string; subtotal: string }
export interface Cart { restaurant_id: string | null; items: CartLine[]; subtotal: string; fees: string; total: string }
export interface Preview extends Cart { confirmation_id: string; prep_minutes: number; travel_minutes: number; eta_minutes: number }
export interface Order { id: string; status: string; restaurant_id: string; items: CartLine[]; subtotal: string; fees: string; total: string; prep_minutes: number; travel_minutes: number; eta_minutes: number; created_at: string; history?: { status: string; created_at: string }[] }
export interface AgentToolTrace { name: string; arguments: unknown; result: unknown; error: string | null; started_at: string; latency_ms: number }
export interface AgentSpecialistTrace { agent: string; status: string; duration_ms: number; error: string | null; usage?: Record<string, unknown> | null }
export interface AgentUsageEvent { at: string; provider: string; model: string; agent?: string; latency_ms?: number; usage: Record<string, unknown> }
export interface AgentTurn { session_id: string; response: string; trace: AgentToolTrace[]; agent_trace?: AgentSpecialistTrace[]; safety_findings?: string[]; usage: AgentUsageEvent[]; cart: Cart | null; preview: Preview | null; pending_confirmation_id: string | null; order?: unknown }
