import { useCallback, useEffect, useRef, useState } from 'react'
import { ArrowLeft, Clock3, LoaderCircle, MapPin, PackageCheck, RefreshCw, ShieldCheck, X } from 'lucide-react'
import { apiJson } from './api'
import type { Order } from './types'
import OrderTimeline from './OrderTimeline'

type OrderDetail = Partial<Order> & { order_id?: number; eta_minutes?: number; status_history?: { status: string; created_at?: string; details?: string }[] }
const money = (value: number | string | undefined) => `₹${Number(value ?? 0).toFixed(2)}`
const statusText = (status: string) => status.replaceAll('_', ' ').toLowerCase().replace(/\b\w/g, (char) => char.toUpperCase())

export default function OrdersDialog({ open, onClose, initialOrderId }: { open: boolean; onClose: () => void; initialOrderId?: number }) {
  const selectedIdRef = useRef<number | undefined>(undefined)
  const [orders, setOrders] = useState<Order[]>([])
  const [selected, setSelected] = useState<OrderDetail | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [cancelId, setCancelId] = useState<number | null>(null)

  const loadOrder = useCallback(async (id: number) => {
    selectedIdRef.current = id
    setError('')
    try { setSelected(await apiJson<OrderDetail>(`/api/genie/orders/${id}`)) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not load order details.') }
  }, [])
  const loadOrders = useCallback(async () => {
    setBusy(true); setError('')
    try {
      const result = await apiJson<{ items: Order[] }>('/api/genie/orders')
      setOrders(result.items)
      if (initialOrderId) await loadOrder(initialOrderId)
      else if (selectedIdRef.current) await loadOrder(selectedIdRef.current)
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not load your orders.') }
    finally { setBusy(false) }
  }, [initialOrderId, loadOrder])
  useEffect(() => {
    const timer = open ? window.setTimeout(() => { void loadOrders() }, 0) : undefined
    return () => { if (timer !== undefined) window.clearTimeout(timer) }
  }, [open, loadOrders])
  useEffect(() => {
    if (!open || !selected || ['DELIVERED', 'CANCELLED'].includes(selected.status ?? '')) return
    const timer = window.setInterval(() => {
      const id = selected.id ?? selected.order_id
      if (id) void loadOrder(id)
    }, 15000)
    return () => window.clearInterval(timer)
  }, [open, selected, loadOrder])

  async function cancelOrder() {
    if (cancelId === null) return
    setBusy(true); setError('')
    try {
      const result = await apiJson<OrderDetail>(`/api/genie/orders/${cancelId}/cancel`, { method: 'POST' })
      setSelected(result)
      setCancelId(null)
      const refreshed = await apiJson<{ items: Order[] }>('/api/genie/orders')
      setOrders(refreshed.items)
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'The order could not be cancelled.') }
    finally { setBusy(false) }
  }

  const orderId = selected?.id ?? selected?.order_id
  const canCancel = selected?.status === 'PLACED' || selected?.status === 'ACCEPTED'
  const itemSubtotal = typeof selected?.item_subtotal === 'number'
    ? selected.item_subtotal
    : (selected?.items?.reduce((sum, item) => sum + Number(item.subtotal ?? item.unit_price * item.quantity), 0) ?? 0)
  const deliveryFee = typeof selected?.delivery_fee === 'number' ? selected.delivery_fee : Math.max(0, Number(selected?.total ?? 0) - itemSubtotal)
  return <>
    <section className="orders-page" aria-labelledby="orders-title">
      <header className="orders-dialog-header"><div><button className="icon-button" aria-label="Back to chat" onClick={onClose}><ArrowLeft size={17} /></button><div><span className="side-label">YOUR ORDER HISTORY</span><h2 id="orders-title">{selected ? `Order #${orderId}` : 'My orders'}</h2></div></div>{selected && <button className="secondary-button" onClick={() => { selectedIdRef.current = undefined; setSelected(null) }}>All orders</button>}</header>
      {error && <p className="orders-error" role="alert">{error}<button onClick={() => void loadOrders()}>Retry</button></p>}
      {busy && !orders.length && <div className="orders-loading"><LoaderCircle className="spin" size={18} /> Loading your orders…</div>}
      {selected ? <div className="order-detail-body">
        <div className="order-detail-status"><PackageCheck size={20} /><div><span>Status</span><strong>{statusText(selected.status ?? 'unknown')}</strong></div><button className="secondary-button" onClick={() => void loadOrder(orderId!)} disabled={busy}><RefreshCw size={13} /> Track order</button></div>
        <section className="order-detail-card"><h3>Order summary</h3>{selected.restaurant?.name && <p><strong>{selected.restaurant.name}</strong></p>}{selected.items?.map((item) => <div className="order-detail-line" key={item.dish_id}><span>{item.quantity} × {item.name}</span><strong>{money(item.subtotal)}</strong></div>)}<div className="order-detail-line"><span>Subtotal</span><strong>{money(itemSubtotal)}</strong></div><div className="order-detail-line"><span>Delivery fee</span><strong>{money(deliveryFee)}</strong></div><div className="order-detail-total"><span>Total payable</span><strong>{money(selected.total)}</strong></div></section>
        <div className="order-detail-address"><MapPin size={15} /><span>{selected.delivery_address ?? 'Delivery address unavailable'}</span></div>
        {selected.eta_minutes && <p className="order-detail-eta"><Clock3 size={14} /> Estimated delivery: {selected.eta_minutes} minutes</p>}
        <OrderTimeline order={selected} />
        {canCancel && <button className="danger-outline-button" disabled={busy} onClick={() => setCancelId(orderId ?? null)}>Cancel order</button>}
      </div> : <div className="orders-list-body">
        {busy && orders.length > 0 && <div className="orders-refreshing"><LoaderCircle className="spin" size={14} /> Refreshing order status…</div>}
        {orders.length ? orders.map((order) => <button className="order-history-card" key={order.id} onClick={() => void loadOrder(order.id)}><span className="order-history-mark"><PackageCheck size={17} /></span><span className="order-history-copy"><strong>{order.restaurant?.name ?? `Restaurant ${order.restaurant_id}`}</strong><small>Order #{order.id} · {new Date(order.created_at).toLocaleDateString()}</small><em>{statusText(order.status)}</em></span><span className="order-history-total">{money(order.total)}</span></button>) : !busy && !error && <div className="orders-empty"><PackageCheck size={24} /><strong>No orders yet</strong><p>Your confirmed orders will appear here.</p></div>}
      </div>}
      <footer className="orders-dialog-footer"><ShieldCheck size={14} /> Order status is provided by Twiggy’s order service.</footer>
    </section>
    {cancelId !== null && <div className="alert-dialog-scrim"><section className="inline-alert-dialog" role="alertdialog" aria-modal="true" aria-labelledby="cancel-order-title" aria-describedby="cancel-order-copy"><div className="confirm-dialog-icon"><X size={18} /></div><h2 id="cancel-order-title">Cancel this order?</h2><p id="cancel-order-copy">Cancellation depends on the order’s current status and restaurant handling. The order service will confirm whether it can be cancelled.</p><div className="confirm-dialog-actions"><button className="secondary-button" disabled={busy} onClick={() => setCancelId(null)}>Keep order</button><button className="danger-button" disabled={busy} onClick={() => void cancelOrder()}>{busy ? 'Cancelling…' : 'Confirm cancellation'}</button></div></section></div>}
  </>
}
