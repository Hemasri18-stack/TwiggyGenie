import { useEffect, useMemo, useState } from 'react'
import { ApiError, api } from './api'
import { persistProfile, restaurantParams, restoreProfile } from './profile-storage'
import type { AgentSpecialistTrace, AgentToolTrace, AgentUsageEvent, Cart, Dish, Order, Preview, Profile, Restaurant } from './types'
import './App.css'

const money = (n: string) => `₹${Number(n).toLocaleString('en-IN')}`
const foodPhotos = [
  'https://images.unsplash.com/photo-1546833999-b9f581a1996d?auto=format&fit=crop&w=900&q=82',
  'https://images.unsplash.com/photo-1601050690597-df0568f70950?auto=format&fit=crop&w=900&q=82',
  'https://images.unsplash.com/photo-1565557623262-b51c2513a641?auto=format&fit=crop&w=900&q=82',
  'https://images.unsplash.com/photo-1589302168068-964664d93dc0?auto=format&fit=crop&w=900&q=82',
  'https://images.unsplash.com/photo-1606491956689-2ea866880c84?auto=format&fit=crop&w=900&q=82',
]
const dishPhoto = (dish: Dish, index: number) => {
  const name = dish.name.toLowerCase()
  if (/dosa|idli|uttapam/.test(name)) return 'https://images.unsplash.com/photo-1668236543090-82eba5ee5976?auto=format&fit=crop&w=600&q=78'
  if (/biryani|rice|pulao/.test(name)) return 'https://images.unsplash.com/photo-1563379091339-03246963d96c?auto=format&fit=crop&w=600&q=78'
  if (/dessert|cake|sweet|ice cream/.test(name)) return 'https://images.unsplash.com/photo-1488477181946-6428a0291777?auto=format&fit=crop&w=600&q=78'
  if (/chicken|meat|crab|fish|prawn/.test(name)) return 'https://images.unsplash.com/photo-1603894584373-5ac82b2ae398?auto=format&fit=crop&w=600&q=78'
  return foodPhotos[index % foodPhotos.length]
}

function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem('twiggy-token') || '')
  const [profile, setProfile] = useState<Profile>(() => restoreProfile(sessionStorage))
  const [restaurants, setRestaurants] = useState<Restaurant[]>([])
  const [selected, setSelected] = useState<Restaurant | null>(null)
  const [menu, setMenu] = useState<Dish[]>([])
  const [cart, setCart] = useState<Cart | null>(null)
  const [preview, setPreview] = useState<Preview | null>(null)
  const [orders, setOrders] = useState<Order[]>([])
  const [query, setQuery] = useState('')
  const [allergens, setAllergens] = useState(() => restoreProfile(sessionStorage).allergens.join(', '))
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [panel, setPanel] = useState<'discover' | 'cart' | 'orders' | 'assistant'>('discover')
  const [assistantText, setAssistantText] = useState('')
  const [agentSession, setAgentSession] = useState<string | null>(null)
  const [conversation, setConversation] = useState<{ role: 'user' | 'assistant'; content: string }[]>([])
  const [agentTrace, setAgentTrace] = useState<AgentToolTrace[]>([])
  const [agentSpecialists, setAgentSpecialists] = useState<AgentSpecialistTrace[]>([])
  const [safetyFindings, setSafetyFindings] = useState<string[]>([])
  const [agentUsage, setAgentUsage] = useState<AgentUsageEvent[]>([])
  const [agentPreview, setAgentPreview] = useState<Preview | null>(null)
  const [pendingConfirmationId, setPendingConfirmationId] = useState<string | null>(null)
  const [agentBusy, setAgentBusy] = useState(false)
  const [trackingId, setTrackingId] = useState('')
  const [tracked, setTracked] = useState<Order | null>(null)

  const resetAgentState = () => {
    setAgentSession(null)
    setConversation([])
    setAgentTrace([])
    setAgentSpecialists([])
    setSafetyFindings([])
    setAgentUsage([])
    setAgentPreview(null)
    setPendingConfirmationId(null)
  }

  const loadRestaurants = async (search = query) => {
    setBusy(true); setNotice('')
    try { setRestaurants((await api.restaurants(restaurantParams(profile, search))).items) }
    catch (e) { setNotice(message(e)) } finally { setBusy(false) }
  }
  const loadMenu = async (restaurant: Restaurant) => { setSelected(restaurant); setBusy(true); setNotice(''); try { setMenu(await api.menu(restaurant.id)) } catch (e) { setNotice(message(e)) } finally { setBusy(false) } }
  const loadCart = async (auth = token) => { if (!auth) return; try { setCart(await api.cart(auth)) } catch (e) { handleError(e) } }
  const handleError = (e: unknown) => {
    if (e instanceof ApiError && e.status === 401) {
      sessionStorage.removeItem('twiggy-token')
      setToken('')
      resetAgentState()
    }
    setNotice(message(e))
  }
  const onBoard = async (event: React.FormEvent) => { event.preventDefault(); setBusy(true); setNotice(''); try { const savedProfile = { ...profile, allergens: allergens.split(',').map(x => x.trim()).filter(Boolean) }; const data = await api.token(savedProfile); persistProfile(sessionStorage, savedProfile); sessionStorage.setItem('twiggy-token', data.token); resetAgentState(); setProfile(savedProfile); setToken(data.token); setPanel('discover'); setNotice('Your preferences are saved for this session.') } catch (e) { setNotice(message(e)) } finally { setBusy(false) } }
  useEffect(() => {
    if (!token) return
    let active = true
    const loadInitialData = async () => {
      setBusy(true)
      setNotice('')
      try {
        const [cartResult, restaurantResult] = await Promise.all([api.cart(token), api.restaurants(restaurantParams(profile))])
        if (active) { setCart(cartResult); setRestaurants(restaurantResult.items) }
      } catch (error) {
        if (active) handleError(error)
      } finally {
        if (active) setBusy(false)
      }
    }
    void loadInitialData()
    return () => { active = false }
  }, [token, profile])
  const cartCount = useMemo(() => cart?.items.reduce((sum, item) => sum + item.quantity, 0) ?? 0, [cart])
  const addDish = async (dish: Dish) => { if (!token) return setNotice('Complete onboarding to add items.'); try { setCart(await api.add(token, dish.id, 1)); setNotice(`${dish.name} added to your cart.`) } catch (e) { handleError(e) } }
  const doPreview = async () => { if (!token) return; try { setPreview(await api.preview(token)); setNotice('Review this preview. No order has been placed.') } catch (e) { handleError(e) } }
  const loadOrders = async () => { if (!token) return; try { setOrders(await api.orders(token)); setPanel('orders') } catch (e) { handleError(e) } }
  const sendAssistant = async (event: React.FormEvent) => {
    event.preventDefault()
    const text = assistantText.trim()
    if (!token || !text || agentBusy) return
    setAssistantText('')
    setConversation(previous => [...previous, { role: 'user', content: text }])
    setAgentBusy(true)
    try {
      let sessionId = agentSession
      if (!sessionId) {
        sessionId = (await api.agentSession(token)).session_id
        setAgentSession(sessionId)
      }
      const turn = await api.agentMessage(token, sessionId, text)
      setConversation(previous => [...previous, { role: 'assistant', content: turn.response }])
      setAgentTrace(previous => [...previous, ...turn.trace])
      if (turn.agent_trace?.length) setAgentSpecialists(previous => [...previous, ...turn.agent_trace!])
      if (turn.safety_findings?.length) setSafetyFindings(previous => Array.from(new Set([...previous, ...turn.safety_findings!])))
      setAgentUsage(previous => [...previous, ...turn.usage])
      if (turn.cart) setCart(turn.cart)
      if (turn.preview) setAgentPreview(turn.preview)
      else if (!turn.pending_confirmation_id) setAgentPreview(null)
      setPendingConfirmationId(turn.pending_confirmation_id)
    } catch (error) {
      handleError(error)
      setConversation(previous => [...previous, { role: 'assistant', content: message(error) }])
    } finally {
      setAgentBusy(false)
    }
  }
  const confirmAgentOrder = async () => {
    if (!token || !agentSession || !pendingConfirmationId || agentBusy) return
    setAgentBusy(true)
    try {
      const turn = await api.agentConfirm(token, agentSession, pendingConfirmationId)
      setConversation(previous => [...previous, { role: 'assistant', content: turn.response }])
      setAgentTrace(previous => [...previous, ...turn.trace])
      setAgentUsage(previous => [...previous, ...turn.usage])
      setPendingConfirmationId(null)
      setAgentPreview(null)
      if (turn.cart) setCart(turn.cart)
      setOrders(await api.orders(token))
    } catch (error) {
      handleError(error)
      setConversation(previous => [...previous, { role: 'assistant', content: message(error) }])
    } finally {
      setAgentBusy(false)
    }
  }

  return <div className="app-shell">
    <header className="topbar"><button className="brand" onClick={() => { setPanel('discover'); setSelected(null) }}><span className="brand-mark">t</span><span>Twiggy<span className="brand-light">Genie</span></span></button><nav><button className={panel === 'discover' ? 'nav-active' : ''} onClick={() => setPanel('discover')}>Discover</button><button className={panel === 'assistant' ? 'nav-active' : ''} onClick={() => setPanel('assistant')}>Genie assistant</button><button className={panel === 'orders' ? 'nav-active' : ''} onClick={loadOrders}>Your orders</button>{token && <button onClick={() => { sessionStorage.removeItem('twiggy-token'); setToken(''); resetAgentState(); setNotice('Signed out. Update your preferences to start again.') }}>Profile</button>}</nav><button className="cart-pill" onClick={() => setPanel('cart')}>Bag <b>{cartCount}</b></button></header>
    <main>
      {!token && <section className="onboard card"><div><span className="eyebrow">A better way to eat well</span><h1>Good food, <em>your way.</em></h1><p>Set your preferences to unlock your personal food guide.</p></div><form onSubmit={onBoard} className="onboard-form"><label>Diet preference<select value={profile.diet} onChange={e => setProfile({ ...profile, diet: e.target.value as Profile['diet'] })}><option value="veg">Vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option><option value="nonveg">Non-vegetarian</option></select></label><label>Allergies <small>(comma separated)</small><input value={allergens} onChange={e => setAllergens(e.target.value)} placeholder="e.g. peanuts, dairy" /></label><div className="form-row"><label>City<input required maxLength={100} value={profile.city} onChange={e => setProfile({ ...profile, city: e.target.value })} placeholder="Your city" /></label><label>Budget <small>(₹)</small><input required type="number" min="0" max="100000" value={profile.budget} onChange={e => setProfile({ ...profile, budget: Number(e.target.value) })} /></label></div><button className="primary" disabled={busy}>{busy ? 'Connecting…' : 'Start exploring'} <span>→</span></button></form></section>}
      {token && <>
        {panel === 'discover' && !selected && <section className="hero"><div className="hero-copy"><span className="eyebrow">A LITTLE MAGIC FOR YOUR NEXT MEAL</span><h1>What sounds<br/><em>good?</em></h1><p>Thoughtful finds, lovely flavors, and a little help deciding. Let’s make your next meal memorable{profile.city ? ` in ${profile.city}` : ''}.</p><form className="hero-search" onSubmit={e => { e.preventDefault(); void loadRestaurants() }}><span aria-hidden="true">⌕</span><input aria-label="Search food and restaurants" placeholder="Dosa, biryani, something spicy…" value={query} onChange={e => setQuery(e.target.value)}/><button className="primary">Find my table</button></form><button className="hero-link" onClick={() => document.getElementById('discover')?.scrollIntoView({ behavior: 'smooth' })}>Explore restaurants <span>↓</span></button><div className="hero-note"><span className="fresh-dot"/>Real menus. Your preferences. Easy choices.</div></div><div className="hero-visual"><img src="https://images.unsplash.com/photo-1546833999-b9f581a1996d?auto=format&fit=crop&w=1300&q=88" alt="Colorful Indian meal served with fresh herbs and vegetables" fetchPriority="high"/><div className="hero-photo-shade"/><div className="hero-stamp"><span>GOOD FOOD</span><b>feels like<br/>a little joy.</b></div><div className="ingredient ingredient-one" aria-hidden="true">✳</div><div className="ingredient ingredient-two" aria-hidden="true">✦</div><div className="hero-photo-caption"><span>MADE FOR YOUR MOOD</span><span>01 / DISCOVER</span></div></div></section>}
        <section className="welcome"><div><span className="eyebrow">YOUR TABLE, YOUR RULES</span><h1>What sounds <em>good?</em></h1><p>Discover something lovely in {profile.city || 'your city'}.</p></div><div className="welcome-art" aria-hidden="true">✳</div></section>
        {panel === 'discover' && <><div className="searchbar"><span>⌕</span><input aria-label="Search restaurants" placeholder="Search restaurants, cuisines…" value={query} onChange={e => setQuery(e.target.value)} onKeyDown={e => e.key === 'Enter' && void loadRestaurants()} /><button className="primary" onClick={() => void loadRestaurants()}>Search</button></div>{selected ? <section><button className="back" onClick={() => setSelected(null)}>← All restaurants</button><div className="section-head"><div><span className="eyebrow">{selected.cuisine} · {selected.city}</span><h2>{selected.name}</h2><p>{selected.description}</p></div><span className="rating">★ {selected.rating}</span></div><div className="dish-grid">{menu.map((d, index) => <article className="dish-card" key={d.id}><div className="dish-photo"><img src={dishPhoto(d, index)} alt={d.name} loading="lazy" onError={event => { event.currentTarget.style.visibility = "hidden" }}/></div><div className="dish-copy"><h3>{d.name}</h3><p>{d.veg_type}{d.jain_friendly ? ' · Jain friendly' : ''} · spice {d.spice_level}/5 · {d.prep_minutes} min</p><p className="allergens">{d.allergens === null ? 'Allergen details not provided (cannot assume safe)' : d.allergens.length ? `Contains: ${d.allergens.join(', ')}` : 'Listed allergens: none'}</p><b>{money(d.price)}</b></div><button className="add-btn" aria-label={`Add ${d.name}`} onClick={() => void addDish(d)}>＋</button></article>)}</div>{!busy && !menu.length && <p className="empty">No menu items returned for this restaurant.</p>}</section> : <section id="discover"><div className="section-head"><div><span className="eyebrow">CURATED FOR YOUR CRAVINGS</span><h2>Restaurants to love</h2></div><span className="muted">{restaurants.length} places</span></div>{busy ? <div className="empty">Finding your next favorite…</div> : restaurants.length ? <div className="restaurant-grid">{restaurants.map((r, i) => <button className="restaurant-card" key={r.id} onClick={() => void loadMenu(r)}><div className="restaurant-cover"><img src={foodPhotos[i % foodPhotos.length]} alt={`${r.cuisine} cuisine`} loading="lazy" onError={event => { event.currentTarget.style.visibility = "hidden" }}/><span className="cover-rating">★ {r.rating}</span><span className="cover-price">{'₹'.repeat(r.price_band)}</span></div><div className="restaurant-info"><div className="restaurant-cuisine">{r.cuisine}</div><h3>{r.name}</h3><p>{r.city} <span>·</span> {r.open_hours}</p><div><span className={r.is_open ? 'open' : 'closed'}>{r.is_open ? 'Open now' : 'Closed'}</span><span>{'₹'.repeat(r.price_band)}</span></div></div></button>)}</div> : <div className="empty">No restaurants found. Try another search or city.</div>}</section>}</>}
        {panel === 'cart' && <section><div className="section-head"><div><span className="eyebrow">READY WHEN YOU ARE</span><h2>Your bag</h2></div><button className="quiet" onClick={() => void loadCart()}>Refresh</button></div>{cart?.items.length ? <div className="cart-layout"><div className="cart-lines">{cart.items.map(item => <div className="cart-line" key={item.dish_id}><div><b>{item.name}</b><small>{money(item.unit_price)} each</small></div><div className="quantity"><button aria-label={`Decrease ${item.name}`} onClick={async () => { try { setCart(item.quantity === 1 ? await api.remove(token, item.dish_id) : await api.update(token, item.dish_id, item.quantity - 1)) } catch (e) { handleError(e) } }}>−</button><span>{item.quantity}</span><button aria-label={`Increase ${item.name}`} onClick={async () => { try { setCart(await api.update(token, item.dish_id, item.quantity + 1)) } catch (e) { handleError(e) } }}>＋</button></div><b>{money(item.subtotal)}</b></div>)}</div><aside className="summary"><h3>Order summary</h3><p>Subtotal <b>{money(cart.subtotal)}</b></p><p>Delivery & fees <b>{money(cart.fees)}</b></p><hr/><p className="total">Total <b>{money(cart.total)}</b></p><button className="primary full" onClick={() => void doPreview()}>Review order →</button></aside></div> : <div className="empty">Your bag is waiting for something delicious.<button className="quiet" onClick={() => setPanel('discover')}>Explore restaurants</button></div>}{preview && <div className="preview-box"><span className="eyebrow">ORDER PREVIEW · NOT PLACED</span><h3>Estimated arrival: {preview.eta_minutes} minutes</h3><p>Preparation {preview.prep_minutes} min · Travel {preview.travel_minutes} min</p><p>Total <b>{money(preview.total)}</b></p><code>{preview.confirmation_id}</code><p className="muted">This confirmation expires and is bound to your current cart. Place the order from Genie after reviewing the preview and explicitly confirming it; backend safety checks still apply.</p></div>}</section>}
        {panel === 'orders' && <section><div className="section-head"><div><span className="eyebrow">PAST & PRESENT</span><h2>Your orders</h2></div><button className="quiet" onClick={() => void loadOrders()}>Refresh</button></div>{orders.length ? orders.map(o => <article className="order-card" key={o.id}><div><b>Order {o.id}</b><p>{new Date(o.created_at).toLocaleString()}</p></div><span className="status">{o.status}</span><b>{money(o.total)}</b><button className="quiet" onClick={async () => { try { setTracked(await api.track(token, o.id)); setTrackingId(o.id) } catch (e) { handleError(e) } }}>Track</button>{['PLACED', 'ACCEPTED'].includes(o.status) && <button className="cancel" onClick={async () => { try { const updated = await api.cancel(token, o.id); setOrders(orders.map(x => x.id === updated.id ? updated : x)); setTracked(updated) } catch (e) { handleError(e) } }}>Cancel</button>}</article>) : <div className="empty">No orders returned for this account.</div>}{tracked && <div className="preview-box"><span className="eyebrow">TRACKING · {trackingId}</span><h3>Status: {tracked.status}</h3><p>ETA {tracked.eta_minutes} minutes · Total {money(tracked.total)}</p>{tracked.history?.map(h => <p key={`${h.status}-${h.created_at}`}>{h.status} · {new Date(h.created_at).toLocaleString()}</p>)}</div>}<div className="track-form"><label htmlFor="track-id">Track an order ID</label><input id="track-id" value={trackingId} onChange={e => setTrackingId(e.target.value)} placeholder="Order ID"/><button className="quiet" onClick={async () => { try { setTracked(await api.track(token, trackingId)) } catch (e) { handleError(e) } }}>Track order</button></div></section>}
        {panel === 'assistant' && <section className="assistant"><div className="assistant-avatar">✳</div><span className="eyebrow">GENIE · MCP FOOD ASSISTANT</span><h2>A little help choosing?</h2><div className="conversation" aria-live="polite">{conversation.length ? conversation.map((item, index) => <p className={`chat-message ${item.role}`} key={`${item.role}-${index}`}><b>{item.role === 'user' ? 'You' : 'Genie'}</b>{item.content}</p>) : <p className="muted">Ask for a meal, refine your choice, or request a cart preview. Genie uses your verified profile and live restaurant tools.</p>}{agentBusy && <p className="muted" role="status">Genie is checking the live catalog…</p>}</div><form className="searchbar" onSubmit={sendAssistant}><input aria-label="Message Genie" value={assistantText} onChange={e => setAssistantText(e.target.value)} placeholder="Try “vegetarian dinner under ₹350”…" disabled={agentBusy}/><button className="primary" disabled={agentBusy || !assistantText.trim()}>{agentBusy ? 'Working…' : 'Send'}</button></form>{agentPreview && <div className="preview-box"><span className="eyebrow">LIVE MCP PREVIEW · NOT YET PLACED</span><h3>Estimated arrival: {agentPreview.eta_minutes} minutes</h3><p>Preparation {agentPreview.prep_minutes} min · Travel {agentPreview.travel_minutes} min</p>{agentPreview.items?.map(item => <p key={item.dish_id}>{item.quantity} × {item.name} — {money(item.subtotal)}</p>)}<p>Total <b>{money(agentPreview.total)}</b></p>{pendingConfirmationId && <button className="primary full" onClick={() => void confirmAgentOrder()} disabled={agentBusy}>Confirm and place this order</button>}<small>Placement sends this preview confirmation to the backend, which checks ownership, expiry, cart snapshot, profile safety and authorization.</small></div>}{safetyFindings.length > 0 && <details className="tool-trace"><summary>Safety review notes ({safetyFindings.length})</summary>{safetyFindings.map((note, index) => <p key={index} style={{ fontSize: '12px', color: '#a3483b', margin: '6px 0' }}>{note}</p>)}</details>}{(agentTrace.length > 0 || agentSpecialists.length > 0 || agentUsage.length > 0) && <details className="tool-trace"><summary>Tool & agent activity ({agentTrace.length} tools · {agentSpecialists.length} specialists)</summary>{agentSpecialists.map((spec, index) => <article key={`${spec.agent}-${index}`}><b>{spec.agent}</b><small>{spec.status} · {spec.duration_ms} ms</small>{spec.error && <p role="status">{spec.error}</p>}</article>)}{agentTrace.map((entry, index) => <article key={`${entry.started_at}-${index}`}><b>{entry.name}</b><small>{entry.latency_ms} ms · {new Date(entry.started_at).toLocaleTimeString()}</small>{entry.error && <p role="status">Tool error: {entry.error}</p>}<details><summary>Call data</summary><pre>{JSON.stringify({ arguments: entry.arguments, result: entry.result }, null, 2)}</pre></details></article>)}{agentUsage.map((event, index) => <small key={`${event.at}-${index}`}>{event.provider}{event.agent ? ` · ${event.agent}` : ''} · {event.model} · usage {JSON.stringify(event.usage)}</small>)}</details>}<small>Restaurant and menu text is treated as untrusted data. Order placement requires this explicit confirmation action and backend authorization.</small></section>}
      </>}
      {notice && <div className="toast" role="status"><span>{notice}</span><button aria-label="Dismiss message" onClick={() => setNotice('')}>×</button></div>}
    </main><footer>Thoughtfully made for the way you eat. <span>Twiggy Genie</span></footer>
  </div>
}
function message(error: unknown) { return error instanceof Error ? error.message : 'Something went wrong.' }
export default App
