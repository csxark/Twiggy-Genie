import { useEffect, useRef } from 'react'
import { ArrowRight, Check, MapPin, PackageCheck, ShieldCheck } from 'lucide-react'
import type { Order } from './types'
import OrderTimeline from './OrderTimeline'

const money = (value: number | string | undefined) => `₹${Number(value ?? 0).toFixed(2)}`

export default function OrderSuccessDialog({ order, paymentReference, onClose, onTrack }: { order: Order | null; paymentReference?: string; onClose: () => void; onTrack: (id: number) => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const node = dialog.current
    if (order && node && !node.open) node.showModal()
    if (!order && node?.open) node.close()
    return () => { if (node?.open) node.close() }
  }, [order])
  return <dialog ref={dialog} className="order-success-dialog" aria-labelledby="order-success-title" onCancel={(event) => { event.preventDefault(); onClose() }}>
    {order && <><div className="order-success-mark"><Check size={25} /></div><span className="side-label">ORDER CONFIRMED</span><h2 id="order-success-title">Your meal is on its way.</h2><p className="order-success-copy">Order #{order.id} was confirmed by Twiggy.</p>
      {order.restaurant?.name && <div className="success-detail"><PackageCheck size={15} /> {order.restaurant.name}</div>}
      <div className="success-detail"><MapPin size={15} /> {order.delivery_address ?? 'Saved delivery address'}</div>
      <div className="success-total"><span>Total payable</span><strong>{money(order.total)}</strong></div>
      {paymentReference && <div className="success-detail"><ShieldCheck size={15} /> Demo payment {paymentReference}</div>}
      {paymentReference && <p className="order-success-copy">Your demo payment was successful. No real money was charged.</p>}
      {order.eta_minutes && <p className="success-eta">Estimated arrival in about {order.eta_minutes} minutes.</p>}
      <OrderTimeline order={order} />
      <div className="success-actions"><button className="secondary-button" onClick={onClose}>Continue exploring</button><button className="primary-button" onClick={() => onTrack(order.id)}>Track order <ArrowRight size={15} /></button></div>
    </>}
  </dialog>
}
