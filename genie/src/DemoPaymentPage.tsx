import { useEffect, useRef, useState } from 'react'
import { ArrowLeft, Check, CircleAlert, CreditCard, LoaderCircle, ShieldCheck, Smartphone } from 'lucide-react'
import { apiJson } from './api'

type PaymentSession = {
  session_ref: string
  status: string
  amount: number
  currency: string
  expires_at: string
  order_id?: number | null
  restaurant?: { name?: string } | null
  items?: { dish_id: string; name: string; quantity: number; subtotal: number }[]
  delivery_address?: string
}

const money = (value: number) => `₹${Number(value).toFixed(2)}`

export default function DemoPaymentPage({ sessionRef, onBack, onSuccess }: {
  sessionRef: string
  onBack: () => void
  onSuccess: (order: unknown, payment: PaymentSession, cart: unknown) => void
}) {
  const onBackRef = useRef(onBack)
  const [session, setSession] = useState<PaymentSession | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => { onBackRef.current = onBack }, [onBack])

  useEffect(() => {
    void apiJson<{ payment_session: PaymentSession }>(`/api/genie/payments/demo/${encodeURIComponent(sessionRef)}`)
      .then((result) => {
        if (['succeeded', 'failed', 'cancelled', 'expired'].includes(result.payment_session.status)) {
          onBackRef.current()
          return
        }
        setSession(result.payment_session)
      })
      .catch((reason) => setError(reason instanceof Error ? reason.message : 'Could not load the demo payment session.'))
  }, [sessionRef])

  async function action(actionName: 'success' | 'failure' | 'cancel') {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      const result = await apiJson<{ payment_session: PaymentSession; order?: unknown; cart?: unknown }>(`/api/genie/payments/demo/${encodeURIComponent(sessionRef)}/${actionName}`, { method: 'POST' })
      setSession(result.payment_session)
      if (actionName === 'success' && result.order) onSuccess(result.order, result.payment_session, result.cart)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The demo payment could not be completed.')
      try {
        const refreshed = await apiJson<{ payment_session: PaymentSession }>(`/api/genie/payments/demo/${encodeURIComponent(sessionRef)}`)
        setSession(refreshed.payment_session)
      } catch {
        // Preserve the current user-facing error without exposing a backend stack trace.
      }
    } finally {
      setBusy(false)
    }
  }

  return <main className="demo-payment-shell">
    <section className="demo-payment-card" aria-label="Twiggy Genie Demo Pay">
      <header><button className="icon-button" aria-label="Back to chat" onClick={onBack}><ArrowLeft size={17} /></button><div><span className="side-label">TWIGGY GENIE DEMO PAY</span><h1>Complete demo payment</h1></div></header>
      <div className="demo-disclosure"><ShieldCheck size={16} /><strong>Demo transaction — no real money charged</strong></div>
      {error && <p className="demo-payment-error" role="alert"><CircleAlert size={15} /> {error}</p>}
      {!session ? <div className="demo-payment-loading"><LoaderCircle className="spin" size={18} /> Loading secure demo session…</div> : <>
        <div className="demo-payment-summary">
          <span>Restaurant</span><strong>{session.restaurant?.name ?? 'Confirmed restaurant'}</strong>
          {(session.items ?? []).map((item) => <div className="demo-payment-line" key={item.dish_id}><span>{item.quantity} × {item.name}</span><strong>{money(item.subtotal)}</strong></div>)}
          <div className="demo-payment-total"><span>Amount payable</span><strong>{money(session.amount)} INR</strong></div>
          <small>Session: {session.session_ref}</small>
        </div>
        <div className="demo-methods">
          <div><Smartphone size={16} /><span><strong>Demo UPI</strong><small>No PIN or real account required</small></span></div>
          <div><CreditCard size={16} /><span><strong>Demo card</strong><small>No card number or real credentials</small></span></div>
        </div>
        <div className="demo-payment-actions">
          <button className="primary-button" disabled={busy || ['pending', 'succeeded', 'failed', 'cancelled', 'expired'].includes(session.status)} onClick={() => void action('success')}>{busy ? <LoaderCircle className="spin" size={16} /> : <Check size={16} />} Simulate successful payment</button>
          <button className="secondary-button" disabled={busy || ['pending', 'succeeded', 'failed', 'cancelled', 'expired'].includes(session.status)} onClick={() => void action('failure')}>Simulate payment failure</button>
          <button className="danger-outline-button" disabled={busy || ['pending', 'succeeded', 'failed', 'cancelled', 'expired'].includes(session.status)} onClick={() => void action('cancel')}>Cancel payment</button>
        </div>
        {session.status === 'pending' && <p className="demo-payment-status pending">Payment is processing. Refreshing or retrying will not submit another order.</p>}
        {session.status !== 'created' && session.status !== 'pending' && <p className={`demo-payment-status ${session.status}`}>Payment status: {session.status}</p>}
      </>}
    </section>
  </main>
}
