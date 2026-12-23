import { memo, useCallback, useEffect, useRef, useState } from 'react'
import {
  ArrowDown, ArrowLeft, ArrowUp, Check, ChefHat, Clock3, Compass,
  LoaderCircle, LogOut, MessageCircle, Plus, Settings2, ShieldCheck, ShoppingBag,
  Sparkles, Square, Utensils, X,
} from 'lucide-react'
import LandingPage from './LandingPage'
import { apiJson, apiUrl } from './api'
import { removeRestaurantTables } from './markdown'
import { MarkdownMessage } from './MarkdownMessage'
import PreferencesDialog from './PreferencesDialog'
import { RestaurantResults } from './RestaurantResults'
import { hasRestaurantSearch } from './restaurantResultsData'
import { consumeSseStream } from './stream'

type Profile = { user_id: number; email: string; name: string | null; city: string; diet: string; allergens: string[]; default_budget: number | null; delivery_address?: string | null }
type ChatMessage = { role: 'assistant' | 'user'; text: string; created_at: string; interrupted?: boolean }
type ToolCall = { id?: string; name: string; status: 'success' | 'failed' | 'running'; summary: string; created_at?: string; arguments?: Record<string, unknown>; result?: unknown }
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

const money = (value: number | string | undefined) => `₹${Number(value ?? 0).toFixed(2)}`
const emptyToolCalls: ToolCall[] = []

function callsForAssistant(message: ChatMessage, index: number, messages: ChatMessage[], tools: ToolCall[]): ToolCall[] {
  if (message.role !== 'assistant' || !message.created_at) return []
  let lastUser: ChatMessage | undefined
  for (let i = index - 1; i >= 0; i -= 1) if (messages[i].role === 'user') { lastUser = messages[i]; break }
  if (!lastUser) return []
  const start = Date.parse(lastUser.created_at)
  const end = Date.parse(message.created_at)
  if (!Number.isFinite(start) || !Number.isFinite(end)) return []
  return tools.filter((tool) => {
    const timestamp = Date.parse(tool.created_at ?? '')
    return Number.isFinite(timestamp) && timestamp >= start && timestamp <= end
  })
}

export default function App() {
  const [route, setRoute] = useState(() => window.location.pathname)
  const [profile, setProfile] = useState<Profile | null>(null)
  const [sessionResolved, setSessionResolved] = useState(false)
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
  const scrollRef = useRef<HTMLDivElement>(null)
  const shouldFollowRef = useRef(true)
  const streamControllerRef = useRef<AbortController | null>(null)
  const streamActiveRef = useRef(false)
  const liveBufferRef = useRef('')
  const liveFlushTimerRef = useRef<number | null>(null)

  const navigate = useCallback((path: '/' | '/app') => {
    if (window.location.pathname !== path) window.history.pushState({}, '', path)
    setRoute(path)
  }, [])
  const openPreferences = useCallback(() => setShowPreferences(true), [])
  const closeCart = useCallback(() => setCartOpen(false), [])

  useEffect(() => {
    const onPopState = () => setRoute(window.location.pathname)
    window.addEventListener('popstate', onPopState)
    return () => window.removeEventListener('popstate', onPopState)
  }, [])

  useEffect(() => {
    if (route !== '/app' && streamActiveRef.current) {
      streamControllerRef.current?.abort(new DOMException('The chat view was closed.', 'AbortError'))
    }
  }, [route])

  const refreshConversation = useCallback(async (id: string, signal?: AbortSignal) => {
    const data = await apiJson<Conversation & { cart: Cart }>(`/api/genie/conversations/${id}`, { signal })
    setConversation(data)
    setCart(data.cart)
    setToolActivity((data.tool_calls ?? []).slice(-8))
    setConversations((items) => items.map((item) => item.id === data.id ? data : item))
    return data
  }, [])

  useEffect(() => {
    if (route !== '/app') return
    const controller = new AbortController()
    void (async () => {
      try {
        const user = await apiJson<Profile>('/api/genie/auth/me', { signal: controller.signal }, 12_000)
        if (controller.signal.aborted) return
        setProfile(user)
        const state = await apiJson<{ conversations: Conversation[]; cart: Cart }>('/api/genie/conversations', { signal: controller.signal }, 45_000)
        if (controller.signal.aborted) return
        setConversations(state.conversations)
        setConversation(state.conversations[0] ?? null)
        setToolActivity((state.conversations[0]?.tool_calls ?? []).slice(-8))
        setCart(state.cart)
      } catch {
        if (!controller.signal.aborted) setProfile(null)
      } finally {
        if (!controller.signal.aborted) setSessionResolved(true)
      }
    })()
    return () => controller.abort()
  }, [route])

  useEffect(() => () => {
    streamControllerRef.current?.abort(new DOMException('The chat view was closed.', 'AbortError'))
    if (liveFlushTimerRef.current !== null) window.clearTimeout(liveFlushTimerRef.current)
  }, [])

  useEffect(() => {
    const node = scrollRef.current
    if (node && shouldFollowRef.current) node.scrollTop = node.scrollHeight
  }, [conversation?.id, conversation?.messages.length, liveText, streaming])

  async function signIn(event: React.FormEvent) {
    event.preventDefault(); setAuthBusy(true); setError('')
    try {
      const payload = authMode === 'signup' ? { ...authForm, allergens: authForm.allergens.split(',').map((value) => value.trim()).filter(Boolean), default_budget: authForm.budget ? Number(authForm.budget) : null } : { email: authForm.email, password: authForm.password }
      const result = await apiJson<{ user: Profile }>(`/api/genie/auth/${authMode}`, { method: 'POST', body: JSON.stringify(payload) }, 20_000)
      setProfile(result.user)
      const state = await apiJson<{ conversations: Conversation[]; cart: Cart }>('/api/genie/conversations', {}, 45_000)
      setConversations(state.conversations); setConversation(state.conversations[0] ?? null); setCart(state.cart)
      setToolActivity((state.conversations[0]?.tool_calls ?? []).slice(-8))
      setSessionResolved(true)
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not sign in.') }
    finally { setAuthBusy(false) }
  }

  const signOut = useCallback(async () => {
    if (streamActiveRef.current) return
    await apiJson('/api/genie/auth/logout', { method: 'POST' }).catch(() => undefined)
    setProfile(null); setConversation(null); setConversations([]); setCart(null)
    navigate('/')
  }, [navigate])

  const newConversation = useCallback(async () => {
    if (streamActiveRef.current) return
    try {
      const created = await apiJson<Conversation>('/api/genie/conversations', { method: 'POST' })
      setConversation(created); setConversations((items) => [created, ...items]); setToolActivity([])
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not start a conversation.') }
  }, [])

  const selectConversation = useCallback(async (id: string) => {
    if (streamActiveRef.current) return
    setError('')
    try { await refreshConversation(id); setToolActivity([]) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not load that conversation.') }
  }, [refreshConversation])

  async function sendMessage(text: string) {
    const trimmed = text.trim()
    const activeConversation = conversation
    if (!trimmed || streamActiveRef.current || !activeConversation) return
    const controller = new AbortController()
    streamControllerRef.current = controller
    streamActiveRef.current = true
    const timeoutId = window.setTimeout(() => controller.abort(new DOMException('The response timed out.', 'TimeoutError')), 180_000)
    let responseText = ''
    let completed = false
    let serverError = false
    setDraft(''); setError(''); setToolActivity([]); setLiveText(''); liveBufferRef.current = ''; setStreaming(true)
    setConversation((current) => current?.id === activeConversation.id ? { ...current, messages: [...current.messages, { role: 'user', text: trimmed, created_at: new Date().toISOString() }] } : current)
    try {
      const response = await fetch(apiUrl(`/api/genie/conversations/${activeConversation.id}/chat`), { method: 'POST', credentials: 'include', signal: controller.signal, headers: { Accept: 'text/event-stream', 'Content-Type': 'application/json' }, body: JSON.stringify({ message: trimmed }) })
      if (!response.ok || !response.body) {
        const body = await response.json().catch(() => ({})) as { detail?: { message?: string } | string; error?: { message?: string } }
        const detail = typeof body.detail === 'object' ? body.detail?.message : body.detail
        throw new Error(detail ?? body.error?.message ?? `Genie could not start this response (${response.status}).`)
      }
      await consumeSseStream(response.body, (event) => {
        let data: Record<string, unknown>
        try { data = JSON.parse(event.data) as Record<string, unknown> }
        catch { setError('Genie sent an unreadable update. The rest of the response can still continue.'); return }
        if (event.event === 'token') {
          responseText += typeof data.text === 'string' ? data.text : ''
          liveBufferRef.current = responseText
          if (liveFlushTimerRef.current === null) liveFlushTimerRef.current = window.setTimeout(() => { setLiveText(liveBufferRef.current); liveFlushTimerRef.current = null }, 50)
        } else if (event.event === 'tool') {
          const trace = { name: String(data.name ?? 'tool'), status: (['running', 'success', 'failed'].includes(String(data.status)) ? String(data.status) : 'failed') as ToolCall['status'], summary: String(data.summary ?? 'Tool update.'), created_at: new Date().toISOString() }
          setToolActivity((current) => {
            const previous = [...current]; const index = previous.findIndex((item) => item.name === trace.name && item.status === 'running')
            if (index >= 0) previous[index] = trace; else previous.push(trace)
            return previous
          })
        } else if (event.event === 'order_preview') {
          setConversation((current) => current?.id === activeConversation.id ? { ...current, pending_order: data as unknown as PendingOrder } : current)
        } else if (event.event === 'error') {
          serverError = true
          setError(typeof data.message === 'string' ? data.message : 'Genie could not finish that response. Please try again.')
        } else if (event.event === 'done') completed = true
      }, controller.signal)
      if (!completed && !serverError && responseText) setError('The connection ended before Genie finished. Your partial response is shown below.')
      else if (!completed && !serverError) setError('The connection ended before Genie finished. Please try again.')
      const saved = await refreshConversation(activeConversation.id)
      if (!completed && responseText) setConversation((current) => current?.id === saved.id ? { ...current, messages: [...current.messages, { role: 'assistant', text: responseText, created_at: new Date().toISOString(), interrupted: true }] } : current)
    } catch (reason) {
      const aborted = controller.signal.aborted
      if (aborted) {
        const timeout = controller.signal.reason instanceof DOMException && controller.signal.reason.name === 'TimeoutError'
        setError(timeout ? 'Genie took too long to respond. Your partial response is still available; please retry.' : 'Response stopped. Your partial response is still available.')
        const saved = await refreshConversation(activeConversation.id).catch(() => null)
        if (responseText) setConversation((current) => current?.id === activeConversation.id ? { ...(saved ?? current), messages: [...(saved ?? current).messages, { role: 'assistant', text: responseText, created_at: new Date().toISOString(), interrupted: true }] } : current)
      } else setError(reason instanceof Error ? reason.message : 'The connection was interrupted. Please try again.')
    } finally {
      window.clearTimeout(timeoutId)
      if (liveFlushTimerRef.current !== null) { window.clearTimeout(liveFlushTimerRef.current); liveFlushTimerRef.current = null }
      streamControllerRef.current = null
      streamActiveRef.current = false
      setStreaming(false); setLiveText(''); liveBufferRef.current = ''
    }
  }

  function stopGeneration() {
    streamControllerRef.current?.abort(new DOMException('Stopped by the user.', 'AbortError'))
  }

  const confirmOrder = useCallback(async (stage: 'initial' | 'additional') => {
    if (!conversation || confirmBusy) return
    setConfirmBusy(true); setError('')
    try {
      const result = await apiJson<{ ok: boolean; needs_additional_approval?: boolean; pending_order?: PendingOrder; order?: { order_id: number }; cart?: Cart }>(`/api/genie/conversations/${conversation.id}/confirm`, { method: 'POST', body: JSON.stringify({ stage }) }, 100_000)
      if (result.needs_additional_approval && result.pending_order) setConversation((current) => current ? { ...current, pending_order: result.pending_order } : current)
      else {
        setConversation((current) => current ? { ...current, pending_order: null } : current)
        if (result.cart) setCart(result.cart)
        await refreshConversation(conversation.id)
      }
    } catch (e) { setError(e instanceof Error ? e.message : 'The order could not be placed.') }
    finally { setConfirmBusy(false) }
  }, [confirmBusy, conversation, refreshConversation])

  if (route !== '/app') return <LandingPage onStart={() => navigate('/app')} />

  if (!sessionResolved) return <main className="auth-shell"><div className="auth-card session-loading"><LoaderCircle className="spin" size={20} /><span>Opening your food finder…</span></div></main>

  if (!profile) return <main className="auth-shell"><div className="auth-card">
    <button className="auth-back" onClick={() => { setError(''); navigate('/') }}><ArrowLeft size={14} /> Back to Twiggy Genie</button>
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
    <ConversationSidebar profile={profile} conversations={conversations} activeId={conversation?.id} busy={streaming} onNew={newConversation} onSelect={selectConversation} onPreferences={openPreferences} onSignOut={signOut} />

    <section className="chat-column">
      <header className="topbar"><div className="mobile-brand"><ChefHat size={19} /> Twiggy Genie</div><div className="topbar-actions"><div className="profile-pill"><span className="online-dot" /> Profile active <span className="pill-divider">·</span> {profile.city}</div><button className="topbar-icon" aria-label="Food preferences" title="Food preferences" onClick={() => setShowPreferences(true)}><Settings2 size={16} /></button><button className="mobile-cart-button" aria-label="Open cart" onClick={() => setCartOpen(true)}><ShoppingBag size={16} /><span>{cart?.items?.length ?? 0}</span></button></div></header>
      <div className="chat-scroll" ref={scrollRef} onScroll={(event) => { const node = event.currentTarget; shouldFollowRef.current = node.scrollHeight - node.scrollTop - node.clientHeight < 100 }}><div className="chat-content">
        <div className="welcome-overline"><Sparkles size={14} /> YOUR PERSONAL FOOD FINDER</div><h1>Good food, <span>good mood.</span></h1><p className="welcome-copy">Tell me what sounds good. I’ll find something that works for you.</p>
        {(!conversation?.messages?.some((message) => message.role === 'user')) && <div className="starter-grid">{starters.map(({ icon: Icon, title, text }) => <button className="starter-card" key={title} disabled={streaming} onClick={() => void sendMessage(text)}><span className="starter-icon"><Icon size={17} /></span><span><strong>{title}</strong><small>{text}</small></span><ArrowUp size={15} className="starter-arrow" /></button>)}</div>}
        <div className="messages"><MessageHistory messages={conversation?.messages ?? []} tools={conversation?.tool_calls ?? emptyToolCalls} avatar={(profile.name || profile.email).slice(0, 1).toUpperCase()} /><StreamingAssistant active={streaming} liveText={liveText} tools={toolActivity} /></div>
        {conversation?.pending_order && <OrderCard pending={conversation.pending_order} busy={confirmBusy} onConfirm={confirmOrder} />}
        {error && <div className="inline-error"><X size={15} /> {error}<button onClick={() => setError('')}><X size={14} /></button></div>}
      </div></div>
      <div className="composer-wrap"><form className="composer" onSubmit={(event) => { event.preventDefault(); void sendMessage(draft) }}><textarea rows={1} value={draft} disabled={streaming} onChange={(e) => setDraft(e.target.value)} onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); void sendMessage(draft) } }} placeholder="Tell Genie what you’re craving…" />{streaming ? <button className="send-button stop-button" type="button" onClick={stopGeneration} aria-label="Stop response" title="Stop response"><Square size={15} /></button> : <button className="send-button" type="submit" disabled={!draft.trim()} aria-label="Send message"><ArrowUp size={18} /></button>}</form><div className="composer-foot"><span><ShieldCheck size={13} /> Your profile’s dietary needs stay protected</span><span>Enter to send · Shift + Enter for a new line</span></div></div>
    </section>

    <CartSidebar cart={cart} open={cartOpen} onClose={closeCart} />
    {showPreferences && <PreferencesDialog profile={profile} onClose={() => setShowPreferences(false)} onSaved={(saved) => { setProfile(saved); setShowPreferences(false) }} />}
  </main>
}

const MessageHistory = memo(function MessageHistory({ messages, tools, avatar }: { messages: ChatMessage[]; tools: ToolCall[]; avatar: string }) {
  return <>{messages.map((message, index) => {
    const related = callsForAssistant(message, index, messages, tools)
    const hasSearch = hasRestaurantSearch(related)
    const displayText = hasSearch ? removeRestaurantTables(message.text) : message.text
    return <article key={`${message.created_at}-${message.role}-${index}`} className={`message-row ${message.role}`}>
      {message.role === 'assistant' && <div className="genie-avatar"><Sparkles size={16} /></div>}
      <div className={`message-bubble ${message.role}`}>
        {message.role === 'assistant' ? <MarkdownMessage>{displayText || (hasSearch ? 'I found a few options that match your preferences.' : message.text)}</MarkdownMessage> : message.text}
        {message.interrupted && <small className="interrupted-note">Response stopped before it finished.</small>}
      </div>
      {message.role === 'user' && <div className="user-avatar">{avatar}</div>}
      {related.length > 0 && <RestaurantResults toolCalls={related} />}
    </article>
  })}</>
})

function activityLabel(name: string): string {
  const labels: Record<string, string> = { search_restaurants: 'Searching restaurants', get_menu: 'Fetching menu', add_to_cart: 'Updating cart', view_cart: 'Checking your cart', preview_order: 'Preparing order preview', track_order: 'Checking order status', cancel_order: 'Updating order status' }
  return labels[name] ?? 'Working with Twiggy'
}

const StreamingAssistant = memo(function StreamingAssistant({ active, liveText, tools }: { active: boolean; liveText: string; tools: ToolCall[] }) {
  if (!active) return null
  const current = [...tools].reverse().find((tool) => tool.status === 'running')
  return <article className="message-row assistant streaming-row" aria-live="polite" aria-atomic="false">
    <div className="genie-avatar"><Sparkles size={16} /></div>
    <div className="streaming-content">
      <div className="streaming-status"><LoaderCircle size={13} className="spin" /> {current ? activityLabel(current.name) : 'Thinking'}</div>
      {liveText ? <div className="message-bubble assistant streaming-text">{liveText}<span className="cursor-block" /></div> : <div className="typing-bubble"><i /><i /><i /></div>}
    </div>
  </article>
})

const ConversationSidebar = memo(function ConversationSidebar({ profile, conversations, activeId, busy, onNew, onSelect, onPreferences, onSignOut }: { profile: Profile; conversations: Conversation[]; activeId?: string; busy: boolean; onNew: () => void; onSelect: (id: string) => void; onPreferences: () => void; onSignOut: () => void }) {
  return <aside className="sidebar">
    <div className="sidebar-brand"><div className="brand-mark small"><ChefHat size={19} /></div><span>twiggy<span className="brand-light">genie</span></span></div>
    <button className="new-chat" onClick={onNew} disabled={busy} title={busy ? 'Wait for or stop the current response first.' : undefined}><Plus size={17} /> New conversation</button>
    <div className="side-label">RECENT</div>
    <nav className="conversation-list">{conversations.map((item) => <button key={item.id} disabled={busy} className={`conversation-link ${activeId === item.id ? 'active' : ''}`} aria-current={activeId === item.id ? 'page' : undefined} onClick={() => onSelect(item.id)}><MessageCircle size={15} /><span>{item.title || 'Food plans'}</span></button>)}</nav>
    <div className="sidebar-bottom"><div className="profile-mini"><div className="avatar">{(profile.name || profile.email).slice(0, 1).toUpperCase()}</div><div><strong>{profile.name || 'Food explorer'}</strong><small>{profile.city} · {profile.diet}</small></div><button className="icon-button" title="Food preferences" aria-label="Food preferences" onClick={onPreferences}><Settings2 size={15} /></button><button className="icon-button" title="Sign out" aria-label="Sign out" disabled={busy} onClick={onSignOut}><LogOut size={16} /></button></div></div>
  </aside>
})

const CartSidebar = memo(function CartSidebar({ cart, open, onClose }: { cart: Cart | null; open: boolean; onClose: () => void }) {
  return <>
    {open && <button className="cart-drawer-scrim" aria-label="Close cart" onClick={onClose} />}
    <aside className={`cart-column ${open ? 'open' : ''}`} aria-label="Your order cart" role={open ? 'dialog' : 'complementary'} aria-modal={open || undefined}>
      <div className="cart-header"><div><span className="side-label">YOUR ORDER</span><h2>Cart <span className="cart-count">{cart?.items?.length ?? 0}</span></h2></div><div className="cart-header-actions">{open && <button className="icon-button cart-close" aria-label="Close cart" onClick={onClose}><X size={17} /></button>}<div className="cart-header-icon"><ShoppingBag size={19} /></div></div></div>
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
  </>
})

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
