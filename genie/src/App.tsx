import { memo, useCallback, useEffect, useRef, useState } from 'react'
import {
  ArrowDown, ArrowLeft, ArrowUp, ChefHat, Compass, Menu, ClipboardList,
  LoaderCircle, LogOut, MessageCircle, Plus, Settings2, ShieldCheck, ShoppingBag,
  Sparkles, Square, Utensils, X,
} from 'lucide-react'
import { heroDining } from './assets/cuisineImages'
import { Tilt3DCard } from './components/dining/ScrollMotion'
import SpotlightCard from './components/react-bits/SpotlightCard'
import { Badge } from './components/ui/badge'
import { Separator } from './components/ui/separator'
import LandingPage from './LandingPage'
import { ApiRequestError, apiJson, apiUrl } from './api'
import { CartPanel } from './CartPanel'
import CheckoutDialog from './CheckoutDialog'
import { removeRestaurantTables } from './markdown'
import { MarkdownMessage } from './MarkdownMessage'
import PreferencesDialog from './PreferencesDialog'
import { RestaurantResults, type MenuDish } from './RestaurantResults'
import { hasRestaurantSearch } from './restaurantResultsData'
import { consumeSseStream } from './stream'
import OrdersDialog from './OrdersDialog'
import OrderSuccessDialog from './OrderSuccessDialog'
import ToolActivity from './ToolActivity'
import DemoPaymentPage from './DemoPaymentPage'
import type { Cart, CartLine, Order, PendingOrder, Profile } from './types'

type ChatMessage = { role: 'assistant' | 'user'; text: string; created_at: string; operation_id?: string; interrupted?: boolean }
type ToolCall = { id?: string; operation_id?: string; name: string; status: 'success' | 'failed' | 'running'; summary: string; created_at?: string; started_at?: string; completed_at?: string; duration_ms?: number; arguments?: Record<string, unknown>; result?: unknown }
type Conversation = { id: string; title: string; messages: ChatMessage[]; tool_calls: ToolCall[]; pending_order?: PendingOrder | null }

const starters = [
  { icon: Utensils, title: 'Spicy under ₹300', text: 'Order something spicy under ₹300.' },
  { icon: Compass, title: 'Vegetarian nearby', text: 'Find vegetarian food near me.' },
  { icon: ShieldCheck, title: 'Jain and safe', text: 'I want Jain food without peanuts.' },
  { icon: Sparkles, title: 'Top rated', text: 'Show me highly rated restaurants.' },
]

const emptyToolCalls: ToolCall[] = []

function callsForAssistant(message: ChatMessage, index: number, messages: ChatMessage[], tools: ToolCall[]): ToolCall[] {
  if (message.role !== 'assistant' || !message.created_at) return []
  let lastUser: ChatMessage | undefined
  for (let i = index - 1; i >= 0; i -= 1) if (messages[i].role === 'user') { lastUser = messages[i]; break }
  if (!lastUser) return []
  const operationId = message.operation_id ?? lastUser.operation_id
  if (operationId) return tools.filter((tool) => tool.operation_id === operationId)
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
  const [mobileNavOpen, setMobileNavOpen] = useState(false)
  const [conversation, setConversation] = useState<Conversation | null>(null)
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [cart, setCart] = useState<Cart | null>(null)
  const [cartBusy, setCartBusy] = useState(false)
  const [cartError, setCartError] = useState('')
  const [previewBusy, setPreviewBusy] = useState(false)
  const [checkoutOpen, setCheckoutOpen] = useState(false)
  const [trackedOrderId, setTrackedOrderId] = useState<number | undefined>()
  const [orderSuccess, setOrderSuccess] = useState<Order | null>(null)
  const [paymentReference, setPaymentReference] = useState('')
  const [replacementDish, setReplacementDish] = useState<{ dish: MenuDish; restaurant: string } | null>(null)
  const [draft, setDraft] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [showJumpToLatest, setShowJumpToLatest] = useState(false)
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

  const navigate = useCallback((path: '/' | '/app' | '/app/orders' | string) => {
    if (window.location.pathname !== path) window.history.pushState({}, '', path)
    setRoute(path)
  }, [])
  const openPreferences = useCallback(() => setShowPreferences(true), [])
  const closeCart = useCallback(() => setCartOpen(false), [])
  const openOrders = useCallback(() => { setTrackedOrderId(undefined); setMobileNavOpen(false); navigate('/app/orders') }, [navigate])
  const syncCart = useCallback((updated: Cart) => {
    setCart(updated)
    setConversation((current) => current?.pending_order ? { ...current, pending_order: null } : current)
    setCheckoutOpen(false)
  }, [])

  useEffect(() => {
    const onPopState = () => setRoute(window.location.pathname)
    window.addEventListener('popstate', onPopState)
    return () => window.removeEventListener('popstate', onPopState)
  }, [])

  useEffect(() => {
    if (route !== '/app' && route !== '/app/orders' && !route.startsWith('/app/payment/') && streamActiveRef.current) {
      streamControllerRef.current?.abort(new DOMException('The chat view was closed.', 'AbortError'))
    }
  }, [route])

  const refreshConversation = useCallback(async (id: string, signal?: AbortSignal) => {
    const data = await apiJson<Conversation & { cart: Cart }>(`/api/genie/conversations/${id}`, { signal })
    setConversation(data)
    setCart(data.cart)
    setToolActivity((data.tool_calls ?? []).slice(-8))
    setCheckoutOpen(Boolean(data.pending_order && data.cart.items.length))
    setConversations((items) => items.map((item) => item.id === data.id ? data : item))
    return data
  }, [])

  useEffect(() => {
    const onUnauthorized = (event: Event) => {
      const detail = (event as CustomEvent<string>).detail
      setProfile(null)
      setConversation(null)
      setConversations([])
      setCart(null)
      setCheckoutOpen(false)
      setOrderSuccess(null)
      setPaymentReference('')
      setToolActivity([])
      setCartError('')
      setReplacementDish(null)
      setShowPreferences(false)
      setSessionResolved(true)
      if (detail) setError(detail)
    }
    window.addEventListener('genie:unauthorized', onUnauthorized)
    return () => window.removeEventListener('genie:unauthorized', onUnauthorized)
  }, [])

  useEffect(() => {
    if (route !== '/app' && route !== '/app/orders' && !route.startsWith('/app/payment/')) return
    if (sessionResolved) return
    const controller = new AbortController()
    void (async () => {
      let resolvedUser: Profile | null = null
      try {
        resolvedUser = await apiJson<Profile>('/api/genie/auth/me', { signal: controller.signal }, 12_000)
        if (controller.signal.aborted) return
        const state = await apiJson<{ conversations: Conversation[]; cart: Cart }>('/api/genie/conversations', { signal: controller.signal }, 25_000)
        if (controller.signal.aborted) return
        setProfile(resolvedUser)
        setConversations(state.conversations)
        setConversation(state.conversations[0] ?? null)
        setCheckoutOpen(Boolean(state.conversations[0]?.pending_order && state.cart.items.length))
        setToolActivity((state.conversations[0]?.tool_calls ?? []).slice(-8))
        setCart(state.cart)
      } catch (reason) {
        if (controller.signal.aborted) return
        if (reason instanceof ApiRequestError && reason.status === 401) {
          setProfile(null)
        } else {
          if (resolvedUser) setProfile(resolvedUser)
          setError(reason instanceof Error ? reason.message : 'Could not load your session.')
        }
      } finally {
        if (!controller.signal.aborted) setSessionResolved(true)
      }
    })()
    return () => controller.abort()
  }, [route, sessionResolved])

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
      setCheckoutOpen(false); setOrderSuccess(null); setPaymentReference(''); setCartError(''); setReplacementDish(null); setShowPreferences(false)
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
    setCheckoutOpen(false); setOrderSuccess(null); setPaymentReference(''); setToolActivity([]); setError(''); setCartError(''); setReplacementDish(null); setShowPreferences(false)
    navigate('/')
  }, [navigate])

  const newConversation = useCallback(async () => {
    if (streamActiveRef.current) return
    setError(''); setCartError('')
    try {
      const created = await apiJson<Conversation>('/api/genie/conversations', { method: 'POST' })
      setConversation(created); setConversations((items) => [created, ...items]); setToolActivity([]); setCheckoutOpen(false); setOrderSuccess(null)
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not start a conversation.') }
  }, [])

  const selectConversation = useCallback(async (id: string) => {
    if (streamActiveRef.current) return
    setError('')
    try { await refreshConversation(id); setToolActivity([]) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not load that conversation.') }
  }, [refreshConversation])

  const addDishToCart = useCallback(async (dish: MenuDish, restaurantName: string) => {
    setCartBusy(true); setCartError('')
    try {
      const requestKey = crypto.randomUUID()
      const updated = await apiJson<Cart>('/api/genie/cart/items', { method: 'POST', headers: { 'Idempotency-Key': requestKey }, body: JSON.stringify({ dish_id: dish.id, quantity: 1 }) })
      syncCart(updated)
    } catch (reason) {
      if (reason instanceof ApiRequestError && reason.code === 'MIXED_RESTAURANTS') setReplacementDish({ dish, restaurant: restaurantName })
      else { const message = reason instanceof Error ? reason.message : 'Could not add this dish.'; setCartError(message); throw new Error(message) }
    } finally { setCartBusy(false) }
  }, [syncCart])

  const changeCartQuantity = useCallback(async (itemId: number, quantity: number) => {
    setCartBusy(true); setCartError('')
    try { syncCart(await apiJson<Cart>(`/api/genie/cart/items/${itemId}`, { method: 'PATCH', body: JSON.stringify({ quantity }) })) }
    catch (reason) { setCartError(reason instanceof Error ? reason.message : 'Could not update this quantity.') }
    finally { setCartBusy(false) }
  }, [syncCart])

  const removeCartItem = useCallback(async (itemId: number) => {
    setCartBusy(true); setCartError('')
    try { syncCart(await apiJson<Cart>(`/api/genie/cart/items/${itemId}`, { method: 'DELETE' })) }
    catch (reason) { setCartError(reason instanceof Error ? reason.message : 'Could not remove this dish.') }
    finally { setCartBusy(false) }
  }, [syncCart])

  const clearCart = useCallback(async () => {
    setCartBusy(true); setCartError('')
    try { syncCart(await apiJson<Cart>('/api/genie/cart', { method: 'DELETE' })) }
    catch (reason) { setCartError(reason instanceof Error ? reason.message : 'Could not clear your cart.') }
    finally { setCartBusy(false) }
  }, [syncCart])

  const replaceCartAndAdd = useCallback(async () => {
    if (!replacementDish) return
    const pending = replacementDish
    setCartBusy(true); setCartError('')
    try {
      await apiJson('/api/genie/cart', { method: 'DELETE' })
      const updated = await apiJson<Cart>('/api/genie/cart/items', { method: 'POST', headers: { 'Idempotency-Key': crypto.randomUUID() }, body: JSON.stringify({ dish_id: pending.dish.id, quantity: 1 }) })
      syncCart(updated); setReplacementDish(null)
    } catch (reason) { setCartError(reason instanceof Error ? reason.message : 'Could not replace the cart.') }
    finally { setCartBusy(false) }
  }, [replacementDish, syncCart])

  const previewOrder = useCallback(async () => {
    if (!conversation || !cart?.items.length || previewBusy) return
    setPreviewBusy(true); setCartError('')
    try {
      const result = await apiJson<{ pending_order: PendingOrder }>(`/api/genie/conversations/${conversation.id}/preview`, { method: 'POST' }, 90_000)
      setConversation((current) => current?.id === conversation.id ? { ...current, pending_order: result.pending_order } : current)
      setCheckoutOpen(true)
    } catch (reason) { setCartError(reason instanceof Error ? reason.message : 'Could not prepare your order preview.') }
    finally { setPreviewBusy(false) }
  }, [cart?.items.length, conversation, previewBusy])

  const viewOrder = useCallback((id: number) => { setTrackedOrderId(id); setOrderSuccess(null); navigate('/app/orders') }, [navigate])
  const openCartPreview = useCallback(() => {
    setCartOpen(false)
    if (conversation?.pending_order) setCheckoutOpen(true)
    else void previewOrder()
  }, [conversation?.pending_order, previewOrder])

  async function sendMessage(text: string) {
    const trimmed = text.trim()
    const activeConversation = conversation
    if (!trimmed || streamActiveRef.current || !activeConversation) return
    const controller = new AbortController()
    const operationId = crypto.randomUUID()
    streamControllerRef.current = controller
    streamActiveRef.current = true
    const timeoutId = window.setTimeout(() => controller.abort(new DOMException('The response timed out.', 'TimeoutError')), 180_000)
    let responseText = ''
    let completed = false
    let serverError = false
    setDraft(''); setError(''); setToolActivity([]); setLiveText(''); liveBufferRef.current = ''; setStreaming(true)
    setConversation((current) => current?.id === activeConversation.id ? { ...current, messages: [...current.messages, { role: 'user', text: trimmed, created_at: new Date().toISOString(), operation_id: operationId }] } : current)
    try {
      const response = await fetch(apiUrl(`/api/genie/conversations/${activeConversation.id}/chat`), { method: 'POST', credentials: 'include', signal: controller.signal, headers: { Accept: 'text/event-stream', 'Content-Type': 'application/json' }, body: JSON.stringify({ message: trimmed, operation_id: operationId }) })
      if (!response.ok || !response.body) {
        const body = await response.json().catch(() => ({})) as { detail?: { message?: string } | string; error?: { message?: string } }
        const detail = typeof body.detail === 'object' ? body.detail?.message : body.detail
        const msg = detail ?? body.error?.message ?? `Genie could not start this response (${response.status}).`
        if (response.status === 401) window.dispatchEvent(new CustomEvent('genie:unauthorized', { detail: msg }))
        throw new Error(msg)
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
          const trace = {
            name: String(data.name ?? 'tool'),
            status: (['running', 'success', 'failed'].includes(String(data.status)) ? String(data.status) : 'failed') as ToolCall['status'],
            summary: String(data.summary ?? 'Tool update.'),
            created_at: new Date().toISOString(),
            started_at: typeof data.started_at === 'string' ? data.started_at : undefined,
            completed_at: typeof data.completed_at === 'string' ? data.completed_at : undefined,
            duration_ms: typeof data.duration_ms === 'number' ? data.duration_ms : undefined,
          }
          setToolActivity((current) => {
            const previous = [...current]; const index = previous.findIndex((item) => item.name === trace.name && item.status === 'running')
            if (index >= 0) previous[index] = trace; else previous.push(trace)
            return previous
          })
        } else if (event.event === 'order_preview') {
          setConversation((current) => current?.id === activeConversation.id ? { ...current, pending_order: data as unknown as PendingOrder } : current)
          setCheckoutOpen(true)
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
      const result = await apiJson<{ ok: boolean; needs_additional_approval?: boolean; pending_order?: PendingOrder; payment_session?: { session_ref: string }; order?: { order_id: number; status: string; total: number; items: CartLine[]; delivery_address?: string; eta_minutes?: number; created_at?: string; restaurant?: { name?: string } }; cart?: Cart }>(`/api/genie/conversations/${conversation.id}/confirm`, { method: 'POST', body: JSON.stringify({ stage }) }, 100_000)
      if (result.needs_additional_approval && result.pending_order) setConversation((current) => current ? { ...current, pending_order: result.pending_order } : current)
      else if (result.payment_session) {
        setConversation((current) => current ? { ...current, pending_order: result.pending_order ?? current.pending_order } : current)
        setCheckoutOpen(false)
        navigate(`/app/payment/demo/${encodeURIComponent(result.payment_session.session_ref)}`)
      }
      else {
        setConversation((current) => current ? { ...current, pending_order: null } : current)
        if (result.cart) setCart(result.cart)
        if (result.order) setOrderSuccess({
          id: result.order.order_id,
          status: result.order.status,
          total: result.order.total,
          items: result.order.items,
          delivery_address: result.order.delivery_address,
          eta_minutes: result.order.eta_minutes,
          created_at: result.order.created_at ?? new Date().toISOString(),
          restaurant: result.order.restaurant ?? conversation.pending_order?.restaurant,
          events: (result.order as unknown as { status_history?: { status: string; created_at?: string; details?: string | null }[] }).status_history?.map((event) => ({
            status: event.status,
            created_at: event.created_at ?? new Date().toISOString(),
            details: event.details,
          })) ?? [],
        })
        setCheckoutOpen(false)
        await refreshConversation(conversation.id)
      }
    } catch (e) { setError(e instanceof Error ? e.message : 'The order could not be placed.') }
    finally { setConfirmBusy(false) }
  }, [confirmBusy, conversation, navigate, refreshConversation])

  if (route === '/') return <LandingPage onStart={() => navigate('/app')} />

  if (!sessionResolved) return <main className="auth-shell"><div className="auth-card session-loading"><LoaderCircle className="spin" size={20} /><span>Opening your food finder…</span></div></main>

  if (!profile) return <main className="auth-shell"><div className="auth-split">
    <aside className="auth-visual" aria-hidden="true">
      <Tilt3DCard maxTilt={5} className="w-full h-full">
        <img src={heroDining} alt="" />
        <div className="auth-visual-scrim" />
        <div className="auth-visual-copy">
          <div className="eyebrow">TWIGGY GENIE CONCIERGE</div>
          <h2>Dining, tailored to your table.</h2>
          <p>Every dish recommendation is checked against your saved diet, allergens and budget before you decide.</p>
        </div>
      </Tilt3DCard>
    </aside>
    <div className="auth-card">
      <button className="auth-back" onClick={() => { setError(''); navigate('/') }}><ArrowLeft size={14} /> Back to Twiggy Genie</button>
      <div className="brand-mark"><ChefHat size={24} /></div><div className="eyebrow">TWIGGY GENIE</div>
      <h1>{authMode === 'login' ? 'Welcome back.' : 'Let’s get you set up.'}</h1><p className="muted">Your personal dining concierge, guided by conversation.</p>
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
    </div>
  </div></main>

  if (route === '/app/orders') return <main className="app-shell orders-route-shell">
    <ConversationSidebar profile={profile} conversations={conversations} activeId={conversation?.id} busy={streaming} mobileOpen={mobileNavOpen} onCloseMobile={() => setMobileNavOpen(false)} onNew={() => { setMobileNavOpen(false); void newConversation(); navigate('/app') }} onSelect={(id) => { setMobileNavOpen(false); void selectConversation(id); navigate('/app') }} onOrders={openOrders} onPreferences={openPreferences} onSignOut={signOut} />
    <section className="orders-route-content">
      <OrdersDialog open={true} initialOrderId={trackedOrderId} onClose={() => navigate('/app')} />
    </section>
  </main>

  if (route.startsWith('/app/payment/demo/')) {
    const sessionRef = decodeURIComponent(route.slice('/app/payment/demo/'.length))
    return <DemoPaymentPage
      sessionRef={sessionRef}
      onBack={() => {
        setCheckoutOpen(false)
        if (conversation) void refreshConversation(conversation.id).catch(() => undefined)
        navigate('/app')
      }}
      onSuccess={(orderResult, paymentSession, cartResult) => {
        setPaymentReference(paymentSession.session_ref)
        setCheckoutOpen(false)
        setConversation((current) => current ? { ...current, pending_order: null } : current)
        if (cartResult && typeof cartResult === 'object') setCart(cartResult as Cart)
        if (conversation) void refreshConversation(conversation.id).catch(() => undefined)
        const raw = orderResult as {
          id?: number
          order_id?: number
          status?: string
          total?: number
          items?: CartLine[]
          delivery_address?: string
          eta_minutes?: number
          created_at?: string
          restaurant?: { name?: string }
          events?: { status: string; created_at?: string; details?: string | null }[]
        }
        setOrderSuccess({
          id: raw.id ?? raw.order_id ?? 0,
          status: raw.status ?? 'PLACED',
          total: raw.total ?? paymentSession.amount,
          items: raw.items ?? [],
          delivery_address: raw.delivery_address ?? paymentSession.delivery_address,
          eta_minutes: raw.eta_minutes,
          created_at: raw.created_at ?? new Date().toISOString(),
          restaurant: raw.restaurant ?? paymentSession.restaurant ?? undefined,
          events: (raw.events ?? []).map((event) => ({
            status: event.status,
            created_at: event.created_at ?? new Date().toISOString(),
            details: event.details,
          })),
        })
        navigate('/app')
      }}
    />
  }

  return <main className="app-shell">
    <ConversationSidebar profile={profile} conversations={conversations} activeId={conversation?.id} busy={streaming} mobileOpen={mobileNavOpen} onCloseMobile={() => setMobileNavOpen(false)} onNew={() => { setMobileNavOpen(false); void newConversation() }} onSelect={(id) => { setMobileNavOpen(false); void selectConversation(id) }} onOrders={openOrders} onPreferences={openPreferences} onSignOut={signOut} />

    <section className="chat-column">
      <header className="topbar"><button className="mobile-nav-button" aria-label="Open navigation" onClick={() => setMobileNavOpen(true)}><Menu size={17} /></button><div className="mobile-brand"><ChefHat size={19} /> Twiggy Genie</div><div className="topbar-actions"><Badge variant="outline" className="profile-pill"><span className="online-dot" /> {profile.diet} · {profile.city}</Badge><button className="topbar-icon" aria-label="Food preferences" title="Food preferences" onClick={openPreferences}><Settings2 size={16} /></button><button className="mobile-cart-button" aria-label="Open cart" onClick={() => setCartOpen(true)}><ShoppingBag size={16} /><span>{cart?.items?.length ?? 0}</span></button></div></header>
      <div className="chat-scroll" ref={scrollRef} onScroll={(event) => { const node = event.currentTarget; const atLatest = node.scrollHeight - node.scrollTop - node.clientHeight < 100; shouldFollowRef.current = atLatest; setShowJumpToLatest((current) => current === !atLatest ? current : !atLatest) }}><div className="chat-content">
        <div className="welcome-overline"><Sparkles size={13} /> YOUR PERSONAL DINING CONCIERGE</div><h1>Good food, <span>good mood.</span></h1><p className="welcome-copy">Tell me what you’re in the mood for. I’ll find something that feels just right.</p>
        {(!conversation?.messages?.some((message) => message.role === 'user')) && <div className="starter-grid">{starters.map(({ icon: Icon, title, text }) => <SpotlightCard key={title} theme="light" spotlightColor="#d94e28" intensity={0.14} borderGlow={0.35} className="starter-spotlight"><button className="starter-card" disabled={streaming} onClick={() => void sendMessage(text)}><span className="starter-icon"><Icon size={17} /></span><span><strong>{title}</strong><small>{text}</small></span><ArrowUp size={15} className="starter-arrow" /></button></SpotlightCard>)}</div>}
        <Separator className="my-2 opacity-60" />
        <div className="messages"><MessageHistory conversationId={conversation?.id ?? 'empty'} messages={conversation?.messages ?? []} tools={conversation?.tool_calls ?? emptyToolCalls} avatar={(profile.name || profile.email).slice(0, 1).toUpperCase()} onAddDish={addDishToCart} /><StreamingAssistant active={streaming} liveText={liveText} tools={toolActivity} /><div className="chat-bottom-anchor" /></div>
        {error && <div className="inline-error"><X size={15} /> {error}<button onClick={() => setError('')}><X size={14} /></button></div>}
      </div></div>
      {showJumpToLatest && <button className="jump-to-latest" onClick={() => { shouldFollowRef.current = true; setShowJumpToLatest(false); const node = scrollRef.current; if (node) node.scrollTop = node.scrollHeight }}><ArrowDown size={14} /> Jump to latest</button>}
      <div className="composer-wrap"><form className="composer" onSubmit={(event) => { event.preventDefault(); void sendMessage(draft) }}><textarea rows={1} value={draft} disabled={streaming} onChange={(e) => setDraft(e.target.value)} onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); void sendMessage(draft) } }} placeholder="Tell Genie what you’re craving…" />{streaming ? <button className="send-button stop-button" type="button" onClick={stopGeneration} aria-label="Stop response" title="Stop response"><Square size={15} /></button> : <button className="send-button" type="submit" disabled={!draft.trim()} aria-label="Send message"><ArrowUp size={18} /></button>}</form><div className="composer-foot"><span><ShieldCheck size={13} /> Your profile’s dietary needs stay protected</span><span>Enter to send · Shift + Enter for a new line</span></div></div>
    </section>

    <CartPanel cart={cart} open={cartOpen} busy={cartBusy} error={cartError} previewBusy={previewBusy} pendingReview={Boolean(conversation?.pending_order && cart?.items?.length)} onClose={closeCart} onQuantity={changeCartQuantity} onRemove={removeCartItem} onClear={clearCart} onReviewPending={() => { setCartOpen(false); setCheckoutOpen(true) }} onPreview={openCartPreview} />
    <CheckoutDialog open={checkoutOpen} pending={conversation?.pending_order ?? null} busy={confirmBusy} error={error} onClose={() => setCheckoutOpen(false)} onConfirm={(stage) => void confirmOrder(stage)} />
    {showPreferences && <PreferencesDialog profile={profile} onClose={() => setShowPreferences(false)} onSaved={(saved) => { setProfile(saved); setShowPreferences(false); void apiJson<Cart>('/api/genie/cart').then(setCart).catch(() => undefined) }} />}
    <OrderSuccessDialog order={orderSuccess} paymentReference={paymentReference} onClose={() => { setOrderSuccess(null); setPaymentReference('') }} onTrack={viewOrder} />
    {replacementDish && <RestaurantReplacementDialog currentRestaurant={cart?.restaurant?.name ?? 'your current restaurant'} nextRestaurant={replacementDish.restaurant} busy={cartBusy} onKeep={() => setReplacementDish(null)} onReplace={() => void replaceCartAndAdd()} />}
  </main>
}

const MessageHistory = memo(function MessageHistory({ conversationId, messages, tools, avatar, onAddDish }: { conversationId: string; messages: ChatMessage[]; tools: ToolCall[]; avatar: string; onAddDish: (dish: MenuDish, restaurantName: string) => Promise<void> }) {
  return <>{messages.map((message, index) => {
    const related = callsForAssistant(message, index, messages, tools)
    const hasSearch = hasRestaurantSearch(related)
    const displayText = hasSearch ? removeRestaurantTables(message.text) : message.text
    return <article key={`${conversationId}-${message.operation_id ?? message.created_at}-${message.role}-${index}`} className={`message-row ${message.role}`}>
      {message.role === 'assistant' && <div className="genie-avatar"><Sparkles size={16} /></div>}
      {message.role === 'assistant' ? <div className="assistant-message-body">
        <div className="message-bubble assistant"><MarkdownMessage>{assistantTextForResults(displayText, related, hasSearch)}</MarkdownMessage>{message.interrupted && <small className="interrupted-note">Response stopped before it finished.</small>}</div>
        {related.length > 0 && <ToolActivity tools={related} />}
        {related.length > 0 && <RestaurantResults toolCalls={related} onAddDish={onAddDish} />}
      </div> : <><div className="message-bubble user">{message.text}</div><div className="user-avatar">{avatar}</div></>}
    </article>
  })}</>
})

function assistantTextForResults(text: string, toolCalls: ToolCall[], hasSearch: boolean): string {
  if (!hasSearch) return text
  const latestSearch = [...toolCalls].reverse().find((call) => call.name === 'search_restaurants' && call.status === 'success')
  const result = latestSearch?.result as { restaurants?: unknown[] } | undefined
  const count = Array.isArray(result?.restaurants) ? result.restaurants.length : 0
  if (count === 0) {
    if (/\b(?:\d+\s+restaurants?|here are|i found|we found)\b/i.test(text)) return 'I couldn’t find restaurants that fit this search. Try another budget or cuisine.'
    return text || 'No restaurants matched this search.'
  }
  if (/\b(?:no|could(?:n['’]t| not)|didn['’]t)\s+(?:find|match|see)\b|\bno restaurants? matched\b/i.test(text)) return 'Here are the restaurants that match your latest request.'
  return text || 'Here are the restaurants that match your latest request.'
}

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
      {tools.length > 0 && <ToolActivity tools={tools} />}
      {liveText ? <div className="message-bubble assistant streaming-text">{liveText}<span className="cursor-block" /></div> : <div className="typing-bubble"><i /><i /><i /></div>}
    </div>
  </article>
})

const ConversationSidebar = memo(function ConversationSidebar({ profile, conversations, activeId, busy, mobileOpen, onCloseMobile, onNew, onSelect, onOrders, onPreferences, onSignOut }: { profile: Profile; conversations: Conversation[]; activeId?: string; busy: boolean; mobileOpen: boolean; onCloseMobile: () => void; onNew: () => void; onSelect: (id: string) => void; onOrders: () => void; onPreferences: () => void; onSignOut: () => void }) {
  return <>
  {mobileOpen && <button className="sidebar-scrim" aria-label="Close navigation" onClick={onCloseMobile} />}
  <aside className={`sidebar ${mobileOpen ? 'mobile-open' : ''}`} aria-label="Main navigation">
    <div className="sidebar-brand"><div className="brand-mark small"><ChefHat size={19} /></div><span>twiggy<span className="brand-light">genie</span></span></div>
    <button className="new-chat" onClick={onNew} disabled={busy} aria-label="New conversation" title={busy ? 'Wait for or stop the current response first.' : 'New conversation'}><Plus size={17} /><span>New conversation</span></button>
    <div className="side-label">RECENT</div>
    <nav className="conversation-list">{conversations.map((item) => <button key={item.id} disabled={busy} className={`conversation-link ${activeId === item.id ? 'active' : ''}`} aria-current={activeId === item.id ? 'page' : undefined} onClick={() => onSelect(item.id)}><MessageCircle size={15} /><span>{item.title || 'Food plans'}</span></button>)}</nav>
    <div className="sidebar-account"><button className="sidebar-order-link" onClick={onOrders}><ClipboardList size={16} /> My orders</button><div className="profile-mini"><div className="avatar">{(profile.name || profile.email).slice(0, 1).toUpperCase()}</div><div><strong>{profile.name || 'Food explorer'}</strong><small>{profile.city} · {profile.diet}</small></div><button className="icon-button" title="Food preferences" aria-label="Food preferences" onClick={onPreferences}><Settings2 size={15} /></button><button className="icon-button" title="Sign out" aria-label="Sign out" disabled={busy} onClick={onSignOut}><LogOut size={16} /></button></div></div>
  </aside>
  </>
})

function RestaurantReplacementDialog({ currentRestaurant, nextRestaurant, busy, onKeep, onReplace }: { currentRestaurant: string; nextRestaurant: string; busy: boolean; onKeep: () => void; onReplace: () => void }) {
  return <div className="alert-dialog-scrim"><section className="inline-alert-dialog" role="alertdialog" aria-modal="true" aria-labelledby="replace-cart-title" aria-describedby="replace-cart-copy"><div className="confirm-dialog-icon"><ShoppingBag size={18} /></div><h2 id="replace-cart-title">Switch restaurants?</h2><p id="replace-cart-copy">Your cart currently contains items from <strong>{currentRestaurant}</strong>. Starting an order from <strong>{nextRestaurant}</strong> will replace your current cart.</p><div className="confirm-dialog-actions"><button className="secondary-button" disabled={busy} onClick={onKeep}>Keep current cart</button><button className="danger-button" disabled={busy} onClick={onReplace}>{busy ? 'Replacing…' : 'Replace cart and add'}</button></div></section></div>
}
