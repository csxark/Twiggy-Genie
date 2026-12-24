import { useEffect, useRef, useState } from 'react'
import { Check, Clock3, MapPin, ShieldCheck, ShoppingBag, X } from 'lucide-react'
import type { PendingOrder } from './types'

const money = (value: number | string | undefined) => `₹${Number(value ?? 0).toFixed(2)}`

export default function CheckoutDialog({ open, pending, busy, error, onClose, onConfirm }: { open: boolean; pending: PendingOrder | null; busy: boolean; error: string; onClose: () => void; onConfirm: (stage: 'initial' | 'additional') => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [now, setNow] = useState(0)
  useEffect(() => {
    const node = dialog.current
    if (open && pending && node && !node.open) node.showModal()
    if ((!open || !pending) && node?.open) node.close()
    return () => { if (node?.open) node.close() }
  }, [open, pending])
  useEffect(() => {
    const start = window.setTimeout(() => setNow(Date.now()), 0)
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => { window.clearTimeout(start); window.clearInterval(timer) }
  }, [])
  if (!pending) return null
  const needsSecond = pending.requires_additional_approval && pending.initial_approved && !pending.additional_approved
  const expired = pending.expires_at ? new Date(pending.expires_at).getTime() <= now : false
  return <dialog ref={dialog} className="checkout-dialog" aria-labelledby="checkout-title" onCancel={(event) => { event.preventDefault(); onClose() }}>
    <header className="checkout-header"><div><span className="side-label">REVIEW BEFORE PLACING</span><h2 id="checkout-title">Confirm your order</h2></div><button className="icon-button" aria-label="Return to cart" onClick={onClose}><X size={18} /></button></header>
    <div className="checkout-scroll">
      <div className="checkout-restaurant"><ShoppingBag size={17} /><strong>{pending.restaurant?.name ?? 'Your restaurant'}</strong><span className="preview-badge"><ShieldCheck size={13} /> Not placed</span></div>
      <section className="checkout-lines" aria-label="Order items">{pending.items.map((item, index) => <div className="checkout-line" key={`${item.dish_id}-${index}`}><span>{item.quantity} × {item.name}</span><strong>{money(item.subtotal)}</strong></div>)}</section>
      <div className="checkout-price-row"><span>Final payable</span><strong>{money(pending.total)}</strong></div>
      <div className="checkout-details"><span><MapPin size={15} /><span>{pending.delivery_address ?? 'Delivery address unavailable'}</span></span><span><Clock3 size={15} /><span>{pending.eta?.eta_minutes ? `${pending.eta.eta_minutes} minute estimated delivery` : 'ETA confirmed with restaurant'}</span></span></div>
      <div className="checkout-safety"><ShieldCheck size={15} /> Genie checked the current cart against your saved diet and allergens.</div>
      {pending.special_instructions && <p className="instructions">“{pending.special_instructions}”</p>}
      {pending.requires_additional_approval && <p className="high-value-note"><ShieldCheck size={15} /> Orders above ₹2,000 require a second explicit approval.</p>}
      {expired && <p className="orders-error" role="alert">This preview expired. Close this review and prepare a fresh preview.</p>}
      {error && <p className="orders-error" role="alert">{error}</p>}
    </div>
    <footer className="checkout-actions"><button className="secondary-button" onClick={onClose} disabled={busy}>Edit cart</button><button className="primary-button" disabled={busy || expired} onClick={() => onConfirm(needsSecond ? 'additional' : 'initial')}>{busy ? 'Confirming…' : expired ? 'Preview expired' : needsSecond ? 'Approve second check and continue' : 'Confirm and continue to demo payment'} {!busy && !expired && <Check size={15} />}</button></footer>
  </dialog>
}
