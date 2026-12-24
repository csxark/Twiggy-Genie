import { Check, Clock3, PackageCheck, XCircle } from 'lucide-react'
import type { Order } from './types'

const statusLabel: Record<string, string> = {
  PLACED: 'Order placed',
  ACCEPTED: 'Order accepted',
  PREPARING: 'Preparing',
  OUT_FOR_DELIVERY: 'Out for delivery',
  DELIVERED: 'Delivered',
  CANCELLED: 'Cancelled',
}

const sequence = ['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED']

export default function OrderTimeline({ order }: { order: Partial<Order> }) {
  const statusHistory = (order as Partial<Order> & { status_history?: { status: string; created_at?: string; details?: string }[] }).status_history
  const events = order.events ?? statusHistory ?? []
  const current = order.status ?? 'PLACED'
  const cancelled = current === 'CANCELLED'
  const knownStatuses = cancelled
    ? ['PLACED', 'CANCELLED']
    : sequence.slice(0, Math.max(sequence.indexOf(current) + 1, 1))
  const historyStatuses = new Set(events.map((event) => event.status))

  return <section className="order-timeline" aria-label="Order status timeline">
    <h3>Order progress</h3>
    {knownStatuses.map((status, index) => {
      const event = events.find((item) => item.status === status)
      const isCurrent = status === current
      const completed = historyStatuses.has(status) || (status !== 'CANCELLED' && sequence.indexOf(status) < sequence.indexOf(current))
      return <div className={`order-event ${completed ? 'completed' : ''} ${isCurrent ? 'current' : ''}`} key={`${status}-${index}`}>
        <i>{completed ? (cancelled && status === 'CANCELLED' ? <XCircle size={11} /> : <Check size={10} />) : <Clock3 size={10} />}</i>
        <div><strong>{statusLabel[status] ?? status}</strong>{event?.created_at && <small>{new Date(event.created_at).toLocaleString()}</small>}{event?.details && <small>{event.details}</small>}</div>
      </div>
    })}
    {!events.length && <p className="timeline-empty">Status history is not available yet.</p>}
    {cancelled && <div className="timeline-disclosure"><PackageCheck size={14} /> This order was cancelled.</div>}
  </section>
}
