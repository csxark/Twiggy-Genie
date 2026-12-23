import { memo, useState } from 'react'
import { ChefHat, Clock3, MapPin, ShieldCheck, Star, Utensils } from 'lucide-react'
import { apiJson } from './api'
import { isRecord, resultFor, type ToolCall } from './restaurantResultsData'

type MatchingDish = { id: string; name: string; price: number | string; veg_type: string; jain_friendly: boolean; allergens: string[]; prep_minutes: number }
type Restaurant = { id: string; name: string; cuisine: string; city: string; rating?: number; eta_minutes?: number; price_from?: number | string; is_open?: boolean; matching_dishes?: MatchingDish[] }
export type MenuDish = MatchingDish & { spice_level?: number; rating?: number }
type MenuResponse = { restaurant?: { name?: string; cuisine?: string; is_open?: boolean }; dishes: MenuDish[] }

const money = (value: number | string) => `₹${Number(value).toFixed(2)}`

function MenuDishCard({ dish, onAdd, adding }: { dish: MenuDish; onAdd: (dish: MenuDish) => void; adding: boolean }) {
  return <div className="menu-result-dish">
    <div className="menu-dish-copy"><strong>{dish.name}</strong><div className="result-tags"><span>{dish.veg_type}</span>{dish.jain_friendly && <span>Jain friendly</span>}{typeof dish.spice_level === 'number' && <span>Spice {dish.spice_level}/5</span>}{dish.allergens?.length > 0 && <span>Contains {dish.allergens.join(', ')}</span>}{typeof dish.prep_minutes === 'number' && <span>{dish.prep_minutes} min prep</span>}</div></div>
    <div className="menu-dish-actions"><b>{money(dish.price)}</b><button type="button" onClick={() => onAdd(dish)} disabled={adding} aria-label={`Add ${dish.name} to cart`}>{adding ? 'Adding…' : 'Add'}</button></div>
  </div>
}

const RestaurantCard = memo(function RestaurantCard({ restaurant, onAddDish }: { restaurant: Restaurant; onAddDish: (dish: MenuDish, restaurantName: string) => Promise<void> }) {
  const [menu, setMenu] = useState<MenuResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [addingDishId, setAddingDishId] = useState('')
  async function loadMenu() {
    setLoading(true); setError('')
    try { setMenu(await apiJson<MenuResponse>(`/api/genie/restaurants/${encodeURIComponent(restaurant.id)}/menu`)) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not load this menu.') }
    finally { setLoading(false) }
  }
  function toggleMenu() {
    if (menu) { setMenu(null); setError(''); return }
    void loadMenu()
  }
  async function addDish(dish: MenuDish) {
    setAddingDishId(dish.id)
    try { await onAddDish(dish, restaurant.name) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not add this dish.') }
    finally { setAddingDishId('') }
  }
  return <article className="restaurant-result-card">
    <div className="restaurant-result-main">
      <div className="restaurant-result-mark"><ChefHat size={17} /></div>
      <div className="restaurant-result-copy"><div className="restaurant-result-title"><h3>{restaurant.name}</h3>{typeof restaurant.is_open === 'boolean' && <span className={`result-open ${restaurant.is_open ? 'open' : 'closed'}`}><i />{restaurant.is_open ? 'Open' : 'Closed'}</span>}</div>
        <p>{restaurant.cuisine}{restaurant.city ? ` · ${restaurant.city}` : ''}</p>
        <div className="restaurant-result-facts">{typeof restaurant.rating === 'number' && <span><Star size={13} fill="currentColor" /> {restaurant.rating.toFixed(1)}</span>}{typeof restaurant.eta_minutes === 'number' && <span><Clock3 size={13} /> {restaurant.eta_minutes} min</span>}{restaurant.price_from !== undefined && <span>From {money(restaurant.price_from)}</span>}</div>
      </div>
    </div>
    <div className="restaurant-result-safe"><ShieldCheck size={14} /> Matches your saved food preferences</div>
    {restaurant.matching_dishes && restaurant.matching_dishes.length > 0 && <div className="matching-dishes">{restaurant.matching_dishes.slice(0, 2).map((dish) => <div className="matching-dish" key={dish.id}><span><Utensils size={12} /> {dish.name}</span><b>{money(dish.price)}</b>{dish.allergens?.length > 0 && <small>Contains {dish.allergens.join(', ')}</small>}</div>)}</div>}
    <button className="explore-menu-button" onClick={() => void toggleMenu()} disabled={loading}>{loading ? 'Loading menu…' : menu ? 'Hide menu' : 'View menu'} {!loading && <span aria-hidden="true">{menu ? '−' : '+'}</span>}</button>
    {error && <p className="restaurant-result-error" role="alert">{error} <button onClick={() => void loadMenu()}>Try again</button></p>}
    {menu && <section className="restaurant-menu-results" aria-label={`Menu for ${restaurant.name}`}><div className="menu-result-heading"><strong>{menu.restaurant?.name ?? restaurant.name} menu</strong><span>{menu.dishes.length} compatible dishes</span></div>{menu.dishes.length ? menu.dishes.slice(0, 8).map((dish) => <MenuDishCard key={dish.id} dish={dish} onAdd={(item) => void addDish(item)} adding={addingDishId === dish.id} />) : <p>No compatible dishes were returned for your saved profile.</p>}</section>}
  </article>
})

export const RestaurantResults = memo(function RestaurantResults({ toolCalls, onAddDish }: { toolCalls: ToolCall[]; onAddDish: (dish: MenuDish, restaurantName: string) => Promise<void> }) {
  const latestSearchIndex = toolCalls.map((call) => call.name).lastIndexOf('search_restaurants')
  const scopedCalls = toolCalls.filter((call, index) => call.name !== 'search_restaurants' || index === latestSearchIndex)
  const blocks = scopedCalls.filter((call) => call.status === 'success' && ['search_restaurants', 'get_menu'].includes(call.name)).map((call) => ({ call, result: resultFor(call) })).filter((item) => item.result)
  return <div className="structured-tool-results">{blocks.map(({ call, result }, index) => {
    if (call.name === 'search_restaurants') {
      const restaurants = Array.isArray(result?.restaurants) ? result.restaurants as Restaurant[] : []
      if (!restaurants.length) return null
      return <section className="restaurant-results" aria-label="Restaurant recommendations" key={`${call.operation_id ?? call.id ?? call.name}-${index}`}><div className="restaurant-results-heading"><strong>{restaurants.length} restaurant{restaurants.length === 1 ? '' : 's'} to explore</strong><span><MapPin size={12} /> Based on your profile</span></div>{restaurants.map((restaurant) => <RestaurantCard key={restaurant.id} restaurant={restaurant} onAddDish={onAddDish} />)}</section>
    }
    const dishes = Array.isArray(result?.dishes) ? result.dishes as MenuDish[] : []
    if (!dishes.length) return null
    const restaurant = isRecord(result?.restaurant) ? result.restaurant : undefined
    return <section className="inline-menu-results" aria-label="Menu results" key={`${call.operation_id ?? call.id ?? call.name}-${index}`}><div className="restaurant-results-heading"><strong>{typeof restaurant?.name === 'string' ? restaurant.name : 'Menu'} · matching dishes</strong><span>{dishes.length} items</span></div>{dishes.slice(0, 8).map((dish) => <MenuDishCard key={dish.id} dish={dish} onAdd={(item) => void onAddDish(item, typeof restaurant?.name === 'string' ? restaurant.name : 'Restaurant')} adding={false} />)}</section>
  })}</div>
})

