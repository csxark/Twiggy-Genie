import { Clock3, MapPin, Star, X } from 'lucide-react'
import { Badge } from './components/ui/badge'
import type { RestaurantComparison as Comparison } from './types'

const money = (value: number | string | undefined) => value === undefined ? 'Unavailable' : `₹${Number(value).toFixed(2)}`

export default function RestaurantComparison({ items, onClose, onChoose, onRemove }: {
  items: Comparison[]
  onClose: () => void
  onChoose: (restaurantId: string) => void
  onRemove: (restaurantId: string) => void
}) {
  if (!items.length) return null
  const lowest = items.map((item) => item.lowest_eligible_dish_price).filter((value): value is number | string => value !== undefined).length
    ? Math.min(...items.filter((item) => item.lowest_eligible_dish_price !== undefined).map((item) => Number(item.lowest_eligible_dish_price)))
    : undefined
  const fastest = items.map((item) => item.estimated_eta).filter((value): value is number => typeof value === 'number').length
    ? Math.min(...items.map((item) => item.estimated_eta).filter((value): value is number => typeof value === 'number'))
    : undefined
  const bestRating = items.map((item) => item.rating).filter((value): value is number => typeof value === 'number').length
    ? Math.max(...items.map((item) => item.rating).filter((value): value is number => typeof value === 'number'))
    : undefined
  return (
    <section className="comparison-view" aria-label="Restaurant comparison">
      <header>
        <div>
          <span className="side-label">COMPARE RESTAURANTS</span>
          <h2>Compare options</h2>
        </div>
        <button className="icon-button" aria-label="Close comparison" onClick={onClose}><X size={17} /></button>
      </header>
      <div className="comparison-grid">
        {items.map((item) => (
          <article className="comparison-card" key={item.restaurant_id}>
            <div className="comparison-card-head">
              {item.rating !== undefined && item.rating === bestRating && items.length > 1 && (
                <Badge variant="secondary" className="mr-auto bg-[#e8f0e6] text-[#36523d] text-[10px]">Top rated</Badge>
              )}
              <button className="icon-button" aria-label={`Remove ${item.name} from comparison`} onClick={() => onRemove(item.restaurant_id)}><X size={14} /></button>
            </div>
            <h3>{item.name}</h3>
            <p><MapPin size={12} /> {item.cuisine ?? 'Cuisine unavailable'}</p>
            <dl>
              <div><dt>Rating</dt><dd className={item.rating === bestRating ? 'best' : ''}>{typeof item.rating === 'number' ? <><Star size={12} fill="currentColor" /> {item.rating.toFixed(1)}</> : 'Unavailable'}</dd></div>
              <div><dt>ETA</dt><dd className={item.estimated_eta === fastest ? 'best' : ''}>{typeof item.estimated_eta === 'number' ? <><Clock3 size={12} /> {item.estimated_eta} min</> : 'Unavailable'}</dd></div>
              <div><dt>Lowest eligible</dt><dd className={item.lowest_eligible_dish_price !== undefined && Number(item.lowest_eligible_dish_price) === lowest ? 'best' : ''}>{money(item.lowest_eligible_dish_price)}</dd></div>
              <div><dt>Eligible dishes</dt><dd>{typeof item.eligible_dish_count === 'number' ? item.eligible_dish_count : 'Unavailable'}</dd></div>
              <div><dt>Status</dt><dd>{typeof item.open === 'boolean' ? (item.open ? 'Open' : 'Closed') : 'Unavailable'}</dd></div>
            </dl>
            <button className="secondary-button" onClick={() => onChoose(item.restaurant_id)}>View menu</button>
          </article>
        ))}
      </div>
    </section>
  )
}
