import { memo, useEffect, useRef, useState } from 'react'
import { ArrowRight, Clock3, Minus, Plus, ShieldCheck, ShoppingBag, Trash2, Utensils, X } from 'lucide-react'
import type { Cart } from './types'

const money = (value: number | string | undefined) => `₹${Number(value ?? 0).toFixed(2)}`

export const CartPanel = memo(function CartPanel({ cart, open, busy, error, previewBusy, pendingReview, onClose, onQuantity, onRemove, onClear, onPreview, onReviewPending }: {
  cart: Cart | null; open: boolean; busy: boolean; error: string; previewBusy: boolean; pendingReview: boolean; onClose: () => void
  onQuantity: (itemId: number, quantity: number) => void; onRemove: (itemId: number) => void; onClear: () => Promise<void>; onPreview: () => void; onReviewPending: () => void
}) {
  const [confirmClear, setConfirmClear] = useState(false)
  const clearDialog = useRef<HTMLDialogElement>(null)
  const closeButton = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    const dialog = clearDialog.current
    if (confirmClear) dialog?.showModal()
    else if (dialog?.open) dialog.close()
    return () => { if (dialog?.open) dialog.close() }
  }, [confirmClear])
  useEffect(() => { if (open) closeButton.current?.focus() }, [open])
  const items = cart?.items ?? []
  return <>
    {open && <button className="cart-drawer-scrim" aria-label="Close cart" onClick={onClose} />}
    <aside className={`cart-column ${open ? 'open' : ''}`} aria-label="Your order cart" role={open ? 'dialog' : 'complementary'} aria-modal={open || undefined}>
      <div className="cart-header"><div><span className="side-label">YOUR ORDER</span><h2>Cart <span className="cart-count">{items.length}</span></h2></div><div className="cart-header-actions">{open && <button ref={closeButton} className="icon-button cart-close" aria-label="Close cart" onClick={onClose}><X size={17} /></button>}<div className="cart-header-icon"><ShoppingBag size={19} /></div></div></div>
      <div className="cart-scroll">
        {items.length ? <>
          {cart?.restaurant?.name && <div className="restaurant-label"><Utensils size={15} /><span>{cart.restaurant.name}</span><span className="restaurant-open"><i /> Active</span></div>}
          <div className="cart-items">{items.map((item) => <div className="cart-item" key={item.id ?? item.dish_id}>
            <div className="dish-copy"><strong>{item.name}</strong><small>{money(item.unit_price)} each</small></div>
            <div className="cart-item-controls"><button aria-label={`Decrease ${item.name}`} disabled={busy} onClick={() => item.quantity <= 1 ? onRemove(item.id!) : onQuantity(item.id!, item.quantity - 1)}><Minus size={13} /></button><span>{item.quantity}</span><button aria-label={`Increase ${item.name}`} disabled={busy || item.quantity >= 99} onClick={() => onQuantity(item.id!, item.quantity + 1)}><Plus size={13} /></button></div>
            <strong className="line-total">{money(item.subtotal)}</strong><button className="remove-cart-item" aria-label={`Remove ${item.name}`} disabled={busy} onClick={() => onRemove(item.id!)}><Trash2 size={14} /></button>
          </div>)}</div>
          <button className="clear-cart-button" disabled={busy} onClick={() => setConfirmClear(true)}><Trash2 size={13} /> Clear cart</button>
        </> : <div className="empty-cart"><div className="empty-cart-art"><ShoppingBag size={22} /></div><strong>Your cart is waiting</strong><p>Explore a restaurant menu and add a dish to get started.</p></div>}
        {error && <p className="cart-error" role="alert">{error}</p>}
        <div className="cart-divider" /><div className="price-row"><span>Subtotal</span><strong>{money(cart?.item_subtotal)}</strong></div><div className="price-row"><span>Delivery fee</span><strong>{money(cart?.delivery_fee)}</strong></div><div className="cart-total"><span>Total payable</span><strong>{money(cart?.total)}</strong></div>
        <div className="eta-note"><Clock3 size={16} /><span>Estimated delivery</span><strong>{cart?.eta?.eta_minutes ? `${cart.eta.eta_minutes} min` : '—'}</strong></div>
        {items.length > 0 && <div className="cart-safe"><ShieldCheck size={15} /><span>Diet and allergen checks apply to every item.</span></div>}
        {items.length > 0 && (pendingReview ? <button className="primary-button cart-preview-button" onClick={onReviewPending} disabled={busy}>Review pending order <ArrowRight size={15} /></button> : <button className="primary-button cart-preview-button" onClick={onPreview} disabled={busy || previewBusy}>{previewBusy ? 'Preparing your order…' : 'Preview order'} {!previewBusy && <ArrowRight size={15} />}</button>)}
      </div>
      <div className="cart-footer"><span>NEED A HAND?</span><p>Genie checks every item against your saved preferences.</p><div className="powered"><span className="powered-dot" /> Powered by Twiggy</div></div>
    </aside>
    <dialog ref={clearDialog} className="confirm-dialog" aria-labelledby="clear-cart-title" onCancel={(event) => { event.preventDefault(); setConfirmClear(false) }}>
      <div className="confirm-dialog-icon"><Trash2 size={18} /></div><h2 id="clear-cart-title">Clear your cart?</h2><p>This removes every item from your current cart.</p>
      <div className="confirm-dialog-actions"><button className="secondary-button" onClick={() => setConfirmClear(false)}>Keep cart</button><button className="danger-button" disabled={busy} onClick={async () => { await onClear(); setConfirmClear(false) }}>Clear cart</button></div>
    </dialog>
  </>
})
