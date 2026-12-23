import { useEffect, useRef, useState } from 'react'
import {
  ArrowDown, ArrowLeft, ArrowUp, Check, CheckCircle2, ChefHat, Clock3, Compass,
  LoaderCircle, LogOut, MessageCircle, Plus, Settings2, ShieldCheck, ShoppingBag,
  Sparkles, Utensils, X,
} from 'lucide-react'
import LandingPage from './LandingPage'
import PreferencesDialog from './PreferencesDialog'
import { apiUrl } from './api'

type Profile = { user_id: number; email: string; name: string | null; city: string; diet: string; allergens: string[]; default_budget: number | null; delivery_address?: string | null }
type ChatMessage = { role: 'assistant' | 'user'; text: string; created_at: string }
type ToolCall = { name: string; status: 'success' | 'failed' | 'running'; summary: string; created_at?: string }
type CartLine = { id?: number; dish_id: string; name: string; quantity: number; unit_price: number; subtotal: number }
type Cart = { restaurant?: { name?: string } | null; items: CartLine[]; item_subtotal: number; delivery_fee: number; total: number; eta?: { eta_minutes?: number } | null }
type PendingOrder = { total: number; items: CartLine[]; restaurant?: { name?: string }; delivery_address?: string; special_instructions?: string | null; eta?: { eta_minutes?: number }; expires_at?: string; requires_additional_approval: boolean; initial_approved: boolean; additional_approved: boolean }
type Conversation = { id: string; title: string; messages: ChatMessage[]; tool_calls: ToolCall[]; pending_order?: PendingOrder | null }

const starters = [
  { icon: Utensils, title: 'Spicy under ₹300', text: 'Order something spicy under ₹300.' },
  { icon: Compass, title: 'Vegetarian nearby', text: 'Find vegetarian food near me.' },
  { icon: ShieldCheck, title: 'Jain and safe', text: 'I want Jain food without peanuts.' },
  { icon: Sparkles, title: 'Top rated', text: 'Show me highly rated restaurants.' },
]

async function api<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(apiUrl(url), { credentials: 'include', ...init, headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) } })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(body?.detail?.message ?? body?.error?.message ?? `Request failed (${response.status})`)
  }
  return response.json() as Promise<T>
}
const money = (value: number | string | undefined) => `₹${Number(value ?? 0).toFixed(2)}`

export default function App() {
  const [profile, setProfile] = useState<Profile | null>(null)
  const [showAuth, setShowAuth] = useState(false)
  const [showPreferences, setShowPreferences] = useState(false)
  const [cartOpen, setCartOpen] = useState(false)
  const [conversation, setConversation] = useState<Conversation | null>(null)
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [cart, setCart] = useState<Cart | null>(null)
  const [draft, setDraft] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [liveText, setLiveText] = useState('')
  const [toolActivity, setToolActivity] = useState<ToolCall[]>([])
  const [error, setError] = useState('')
  const [authBusy, setAuthBusy] = useState(false)
  const [authMode, setAuthMode] = useState<'login' | 'signup'>('login')
  const [authForm, setAuthForm] = useState({ name: '', email: '', password: '', city: 'Bengaluru', diet: 'nonveg', allergens: '', budget: '', delivery_address: '' })
  const [confirmBusy, setConfirmBusy] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)

  async function refreshConversation(id: string) {
    const data = await api<Conversation & { cart: Cart }>(`/api/genie/conversations/${id}`)
    setConversation(data)
    setCart(data.cart)
    setToolActivity((data.tool_calls ?? []).slice(-8).map((tool) => ({ name: tool.name, status: tool.status, summary: tool.status === 'success' ? 'Completed' : 'Failed', created_at: tool.created_at })))
    setConversations((items) => items.map((item) => item.id === data.id ? data : item))
  }

  useEffect(() => {
    api<Profile>('/api/genie/auth/me').then(async (user) => {
      setProfile(user)
      const state = await api<{ conversations: Conversation[]; cart: Cart }>('/api/genie/conversations')
      setConversations(state.conversations)
      setCart(state.cart)
      if (state.conversations[0]) await refreshConversation(state.conversations[0].id)
    }).catch(() => setProfile(null))
  }, [])

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: streaming ? 'smooth' : 'auto', block: 'end' }) }, [conversation?.messages.length, liveText, streaming])

  async function signIn(event: React.FormEvent) {
    event.preventDefault(); setAuthBusy(true); setError('')
    try {
      const payload = authMode === 'signup' ? { ...authForm, allergens: authForm.allergens.split(',').map((value) => value.trim()).filter(Boolean), default_budget: authForm.budget ? Number(authForm.budget) : null } : { email: authForm.email, password: authForm.password }
      const result = await api<{ user: Profile }>(`/api/genie/auth/${authMode}`, { method: 'POST', body: JSON.stringify(payload) })
      setProfile(result.user)
      const state = await api<{ conversations: Conversation[]; cart: Cart }>('/api/genie/conversations')
      setConversations(state.conversations); setCart(state.cart)
      if (state.conversations[0]) await refreshConversation(state.conversations[0].id)
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not sign in.') }
    finally { setAuthBusy(false) }
  }

  async function signOut() {
    await api('/api/genie/auth/logout', { method: 'POST' }).catch(() => undefined)
    setProfile(null); setConversation(null); setCart(null)
  }

  async function newConversation() {
    try {
      const created = await api<Conversation>('/api/genie/conversations', { method: 'POST' })
      setConversation(created); setConversations((items) => [created, ...items]); setToolActivity([])
      const data = await api<Conversation & { cart: Cart }>(`/api/genie/conversations/${created.id}`)
      setCart(data.cart)
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not start a conversation.') }
  }

  async function sendMessage(text: string) {
    const trimmed = text.trim()
    if (!trimmed || streaming || !conversation) return
    setDraft(''); setError(''); setToolActivity([]); setLiveText(''); setStreaming(true)
    setConversation((current) => current ? { ...current, messages: [...current.messages, { role: 'user', text: trimmed, created_at: new Date().toISOString() }] } : current)
    try {
      const response = await fetch(apiUrl(`/api/genie/conversations/${conversation.id}/chat`), { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: trimmed }) })
      if (!response.ok || !response.body) {
        const body = await response.json().catch(() => ({}))
        throw new Error(body?.detail?.message ?? 'Genie could not start this response.')
      }
      const reader = response.body.getReader(); const decoder = new TextDecoder(); let buffer = ''
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const events = buffer.split('\n\n'); buffer = events.pop() ?? ''
        for (const raw of events) {
          const eventName = raw.match(/^event: (.+)$/m)?.[1]; const dataText = raw.match(/^data: (.+)$/m)?.[1]
          if (!eventName || !dataText) continue
          const data = JSON.parse(dataText) as Record<string, unknown>
          if (eventName === 'token') setLiveText((current) => current + String(data.text ?? ''))
          if (eventName === 'tool') {
            const trace = { name: String(data.name), status: String(data.status) as ToolCall['status'], summary: String(data.summary), created_at: new Date().toISOString() }
            setToolActivity((current) => {
              const previous = [...current]; const index = previous.findIndex((item) => item.name === trace.name && item.status === 'running')
              if (index >= 0) previous[index] = trace; else previous.push(trace)
              return previous
            })
          }
          if (eventName === 'order_preview') setConversation((current) => current ? { ...current, pending_order: data as unknown as PendingOrder } : current)
          if (eventName === 'error') setError(String(data.message ?? 'Genie could not finish that response.'))
        }
      }
      await refreshConversation(conversation.id)
    } catch (e) { setError(e instanceof Error ? e.message : 'The connection was interrupted.') }
    finally { setStreaming(false); setLiveText('') }
  }

  async function confirmOrder(stage: 'initial' | 'additional') {
    if (!conversation || confirmBusy) return
    setConfirmBusy(true); setError('')
    try {
      const result = await api<{ ok: boolean; needs_additional_approval?: boolean; pending_order?: PendingOrder; order?: { order_id: number }; cart?: Cart }>(`/api/genie/conversations/${conversation.id}/confirm`, { method: 'POST', body: JSON.stringify({ stage }) })
      if (result.needs_additional_approval && result.pending_order) setConversation((current) => current ? { ...current, pending_order: result.pending_order } : current)
      else {
        setConversation((current) => current ? { ...current, pending_order: null } : current)
        if (result.cart) setCart(result.cart)
        await refreshConversation(conversation.id)
      }
    } catch (e) { setError(e instanceof Error ? e.message : 'The order could not be placed.') }
    finally { setConfirmBusy(false) }
  }

  if (!profile && !showAuth) return <LandingPage onStart={() => setShowAuth(true)} />

  if (!profile) return <main className="auth-shell"><div className="auth-card">
    <button className="auth-back" onClick={() => { setShowAuth(false); setError('') }}><ArrowLeft size={14} /> Back to Twiggy Genie</button>
    <div className="brand-mark"><ChefHat size={26} /></div><div className="eyebrow">TWIGGY GENIE</div>
    <h1>{authMode === 'login' ? 'Welcome back.' : 'Let’s get you set up.'}</h1><p className="muted">Your neighborhood food, found by conversation.</p>
    <form onSubmit={signIn} className="auth-form">
      {authMode === 'signup' && <label>Name<input required autoComplete="name" value={authForm.name} onChange={(e) => setAuthForm({ ...authForm, name: e.target.value })} placeholder="Your name" /></label>}
      <label>Email<input required type="email" autoComplete="email" value={authForm.email} onChange={(e) => setAuthForm({ ...authForm, email: e.target.value })} placeholder="you@example.com" /></label>
      <label>Password<input required minLength={8} type="password" autoComplete={authMode === 'login' ? 'current-password' : 'new-password'} value={authForm.password} onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })} placeholder="At least 8 characters" /></label>
      {authMode === 'signup' && <label>City<select value={authForm.city} onChange={(e) => setAuthForm({ ...authForm, city: e.target.value })}>{['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune'].map((city) => <option key={city}>{city}</option>)}</select></label>}
      {authMode === 'signup' && <div className="preference-grid"><label>Diet<select value={authForm.diet} onChange={(e) => setAuthForm({ ...authForm, diet: e.target.value })}><option value="veg">Vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option><option value="nonveg">No restriction</option></select></label><label>Budget<input type="number" min="1" step="1" value={authForm.budget} onChange={(e) => setAuthForm({ ...authForm, budget: e.target.value })} placeholder="₹ optional" /></label></div>}
      {authMode === 'signup' && <label>Allergens<input value={authForm.allergens} onChange={(e) => setAuthForm({ ...authForm, allergens: e.target.value })} placeholder="Peanuts, shellfish…" /><small className="field-help">Separate allergens with commas.</small></label>}
      {authMode === 'signup' && <label>Delivery address<input value={authForm.delivery_address} onChange={(e) => setAuthForm({ ...authForm, delivery_address: e.target.value })} placeholder="Add one now or later" /></label>}
      {error && <p className="error-text">{error}</p>}
      <button className="primary-button full-button" disabled={authBusy}>{authBusy ? <LoaderCircle className="spin" size={17} /> : null}{authMode === 'login' ? 'Sign in' : 'Create account'} <ArrowUp size={16} /></button>
    </form>
    <div className="auth-switch">{authMode === 'login' ? 'New to Twiggy?' : 'Already have an account?'} <button onClick={() => { setAuthMode(authMode === 'login' ? 'signup' : 'login'); setError('') }}>{authMode === 'login' ? 'Create an account' : 'Sign in'}</button></div>
    <div className="secure-note"><ShieldCheck size={15} /> Private session, protected with an HTTP-only cookie</div>
  </div></main>

  return <main className="app-shell">
    <aside className="sidebar">
      <div className="sidebar-brand"><div className="brand-mark small"><ChefHat size={19} /></div><span>twiggy<span className="brand-light">genie</span></span></div>
      <button className="new-chat" onClick={newConversation}><Plus size={17} /> New conversation</button>
      <div className="side-label">RECENT</div>
      <nav className="conversation-list">{conversations.map((item) => <button key={item.id} className={`conversation-link ${conversation?.id === item.id ? 'active' : ''}`} onClick={async () => { await refreshConversation(item.id); setToolActivity([]) }}><MessageCircle size={15} /><span>{item.title || 'Food plans'}</span></button>)}</nav>
      <div className="sidebar-bottom"><div className="profile-mini"><div className="avatar">{(profile.name || profile.email).slice(0, 1).toUpperCase()}</div><div><strong>{profile.name || 'Food explorer'}</strong><small>{profile.city} · {profile.diet}</small></div><button className="icon-button" title="Food preferences" aria-label="Food preferences" onClick={() => setShowPreferences(true)}><Settings2 size={15} /></button><button className="icon-button" title="Sign out" aria-label="Sign out" onClick={signOut}><LogOut size={16} /></button></div></div>
    </aside>

    <section className="chat-column">
      <header className="topbar"><div className="mobile-brand"><ChefHat size={19} /> Twiggy Genie</div><div className="topbar-actions"><div className="profile-pill"><span className="online-dot" /> Profile active <span className="pill-divider">·</span> {profile.city}</div><button className="topbar-icon" aria-label="Food preferences" title="Food preferences" onClick={() => setShowPreferences(true)}><Settings2 size={16} /></button><button className="mobile-cart-button" aria-label="Open cart" onClick={() => setCartOpen(true)}><ShoppingBag size={16} /><span>{cart?.items?.length ?? 0}</span></button></div></header>
      <div className="chat-scroll"><div className="chat-content">
        <div className="welcome-overline"><Sparkles size={14} /> YOUR PERSONAL FOOD FINDER</div><h1>Good food, <span>good mood.</span></h1><p className="welcome-copy">Tell me what sounds good. I’ll find something that works for you.</p>
        {(!conversation?.messages?.some((message) => message.role === 'user')) && <div className="starter-grid">{starters.map(({ icon: Icon, title, text }) => <button className="starter-card" key={title} onClick={() => void sendMessage(text)}><span className="starter-icon"><Icon size={17} /></span><span><strong>{title}</strong><small>{text}</small></span><ArrowUp size={15} className="starter-arrow" /></button>)}</div>}
        <div className="messages">
          {conversation?.messages.map((message, index) => <article key={`${message.created_at}-${index}`} className={`message-row ${message.role}`}>
            {message.role === 'assistant' && <div className="genie-avatar"><Sparkles size={16} /></div>}<div className={`message-bubble ${message.role}`}>{message.text}</div>{message.role === 'user' && <div className="user-avatar">{(profile.name || profile.email).slice(0, 1).toUpperCase()}</div>}
          </article>)}
          {toolActivity.length > 0 && <div className="tool-trace"><div className="trace-heading"><span className="trace-live" /> GENIE ACTIVITY</div>{toolActivity.map((tool, index) => <div className="trace-row" key={`${tool.name}-${index}`}><span className={`trace-status ${tool.status}`}>{tool.status === 'running' ? <LoaderCircle size={14} className="spin" /> : tool.status === 'success' ? <CheckCircle2 size={14} /> : <X size={14} />}</span><div><strong>{tool.name.replaceAll('_', ' ')}</strong><small>{tool.summary}</small></div></div>)}</div>}
          {streaming && liveText && <article className="message-row assistant"><div className="genie-avatar"><Sparkles size={16} /></div><div className="message-bubble assistant streaming-text">{liveText}<span className="cursor-block" /></div></article>}
          {streaming && !liveText && <div className="message-row assistant"><div className="genie-avatar"><Sparkles size={16} /></div><div className="typing-bubble"><i /><i /><i /></div></div>}
          <div ref={bottomRef} />
        </div>
        {conversation?.pending_order && <OrderCard pending={conversation.pending_order} busy={confirmBusy} onConfirm={confirmOrder} />}
        {error && <div className="inline-error"><X size={15} /> {error}<button onClick={() => setError('')}><X size={14} /></button></div>}
      </div></div>
      <div className="composer-wrap"><form className="composer" onSubmit={(event) => { event.preventDefault(); void sendMessage(draft) }}><textarea rows={1} value={draft} disabled={streaming} onChange={(e) => setDraft(e.target.value)} onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); void sendMessage(draft) } }} placeholder="Tell Genie what you’re craving…" /><button className="send-button" type="submit" disabled={streaming || !draft.trim()} aria-label="Send message">{streaming ? <LoaderCircle size={17} className="spin" /> : <ArrowUp size={18} />}</button></form><div className="composer-foot"><span><ShieldCheck size={13} /> Your profile’s dietary needs stay protected</span><span>Enter to send · Shift + Enter for a new line</span></div></div>
    </section>

    {cartOpen && <button className="cart-drawer-scrim" aria-label="Close cart" onClick={() => setCartOpen(false)} />}
    <aside className={`cart-column ${cartOpen ? 'open' : ''}`}>
      <div className="cart-header"><div><span className="side-label">YOUR ORDER</span><h2>Cart <span className="cart-count">{cart?.items?.length ?? 0}</span></h2></div><div className="cart-header-actions">{cartOpen && <button className="icon-button cart-close" aria-label="Close cart" onClick={() => setCartOpen(false)}><X size={17} /></button>}<div className="cart-header-icon"><ShoppingBag size={19} /></div></div></div>
      <div className="cart-scroll">
        {cart?.items?.length ? <>
          {cart.restaurant?.name && <div className="restaurant-label"><ChefHat size={15} /><span>{cart.restaurant.name}</span><span className="restaurant-open"><i /> Active</span></div>}
          <div className="cart-items">{cart.items.map((item, index) => <div className="cart-item" key={`${item.dish_id}-${index}`}><div className="dish-marker">{item.name.toLowerCase().includes('chicken') ? 'C' : 'V'}</div><div className="dish-copy"><strong>{item.name}</strong><small>Qty {item.quantity} <span>·</span> {money(item.unit_price)} each</small></div><strong className="line-total">{money(item.subtotal)}</strong></div>)}</div>
        </> : <div className="empty-cart"><div className="empty-cart-art"><ShoppingBag size={22} /></div><strong>Your cart is waiting</strong><p>Tell Genie what you’re craving and your picks will show up here.</p></div>}
        <div className="cart-divider" /><div className="price-row"><span>Subtotal</span><strong>{money(cart?.item_subtotal)}</strong></div><div className="price-row"><span>Delivery fee</span><strong>{money(cart?.delivery_fee)}</strong></div><div className="cart-total"><span>Total payable</span><strong>{money(cart?.total)}</strong></div>
        <div className="eta-note"><Clock3 size={16} /><span>Estimated delivery</span><strong>{cart?.eta?.eta_minutes ? `${cart.eta.eta_minutes} min` : '—'}</strong></div>
        {cart?.items?.length ? <div className="cart-safe"><ShieldCheck size={15} /><span>Diet and allergen checks apply to every item.</span></div> : null}
      </div>
      <div className="cart-footer"><span>NEED A HAND?</span><p>Genie checks every item against your saved preferences.</p><div className="powered"><span className="powered-dot" /> Powered by Twiggy</div></div>
    </aside>
    {showPreferences && <PreferencesDialog profile={profile} onClose={() => setShowPreferences(false)} onSaved={(saved) => { setProfile(saved); setShowPreferences(false) }} />}
  </main>
}

function OrderCard({ pending, busy, onConfirm }: { pending: PendingOrder; busy: boolean; onConfirm: (stage: 'initial' | 'additional') => void }) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [])
  const needsSecond = pending.requires_additional_approval && pending.initial_approved && !pending.additional_approved
  const expired = pending.expires_at ? new Date(pending.expires_at).getTime() <= now : false
  return <section className="order-preview-card">
    <div className="preview-head"><div className="preview-icon"><ShoppingBag size={18} /></div><div><span className="side-label">REVIEW BEFORE PLACING</span><h3>Order preview</h3></div><span className="preview-badge"><ShieldCheck size={13} /> Not placed</span></div>
    {pending.restaurant?.name && <div className="preview-restaurant"><ChefHat size={15} /> {pending.restaurant.name}</div>}
    <div className="preview-lines">{pending.items.map((item, index) => <div className="preview-line" key={`${item.dish_id}-${index}`}><span>{item.quantity} × {item.name}</span><strong>{money(item.subtotal)}</strong></div>)}</div>
    <div className="preview-total"><span>Final total</span><strong>{money(pending.total)}</strong></div>
    <div className="preview-details"><span><Clock3 size={14} /> {pending.eta?.eta_minutes ? `${pending.eta.eta_minutes} min` : 'ETA confirmed with restaurant'}</span><span>Deliver to {pending.delivery_address}</span></div>
    {pending.special_instructions && <p className="instructions">“{pending.special_instructions}”</p>}
    {pending.requires_additional_approval && <div className="high-value-note"><ShieldCheck size={15} /> Over ₹2,000 needs a separate second approval.</div>}
    <button disabled={busy || expired} onClick={() => onConfirm(needsSecond ? 'additional' : 'initial')} className="primary-button place-button">{busy ? <LoaderCircle size={16} className="spin" /> : <Check size={16} />}{expired ? 'Preview expired' : needsSecond ? 'Approve second check' : 'Approve this exact order'}{!busy && !expired && <ArrowDown size={16} />}</button>
    <p className="approval-caption">{needsSecond ? 'This is an additional approval for this exact total.' : 'Your order is only placed after you approve this preview.'}</p>
  </section>
}
