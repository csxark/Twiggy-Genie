import { memo, useState } from 'react'
import { Check, Clock3, MapPin, ShieldCheck, Star, Utensils, ChevronDown, ChevronUp } from 'lucide-react'
import { apiJson } from './api'
import { cuisineImage } from './assets/cuisineImages'
import { Tilt3DCard } from './components/dining/ScrollMotion'
import { isRecord, resultFor, type ToolCall } from './restaurantResultsData'
import RestaurantComparison from './RestaurantComparison'
import AlternativeSuggestions from './AlternativeSuggestions'
import type { RecommendationReason, RestaurantComparison as RestaurantComparisonType, AlternativeResult, SearchAlternative } from './types'

type MatchingDish = { id: string; name: string; price: number | string; veg_type: string; jain_friendly: boolean; allergens: string[]; prep_minutes: number }
type Restaurant = { id: string; name: string; cuisine: string; city: string; rating?: number; eta_minutes?: number; price_from?: number | string; is_open?: boolean; matching_dishes?: MatchingDish[]; recommendation_reasons?: RecommendationReason[]; eligible_dish_count?: number; score?: number }
export type MenuDish = MatchingDish & { spice_level?: number; rating?: number }
type MenuResponse = { restaurant?: { name?: string; cuisine?: string; is_open?: boolean }; dishes: MenuDish[] }

const money = (value: number | string) => `₹${Number(value).toFixed(2)}`

function MenuDishCard({ dish, onAdd, adding, added }: { dish: MenuDish; onAdd: (dish: MenuDish) => void; adding: boolean; added?: boolean }) {
  const vegLower = (dish.veg_type ?? '').toLowerCase()
  const isVeg = vegLower.includes('veg') && !vegLower.includes('non')
  return (
    <div className="menu-result-dish">
      <div className="menu-dish-copy">
        <strong>{dish.name}</strong>
        <div className="result-tags">
          <span className={isVeg ? 'tag-veg' : ''}>{dish.veg_type}</span>
          {dish.jain_friendly && <span className="tag-jain">Jain friendly</span>}
          {typeof dish.spice_level === 'number' && <span>Spice {dish.spice_level}/5</span>}
          {dish.allergens?.length > 0 && <span className="tag-allergen">Contains {dish.allergens.join(', ')}</span>}
          {typeof dish.prep_minutes === 'number' && <span>{dish.prep_minutes} min prep</span>}
        </div>
      </div>
      <div className="menu-dish-actions">
        <b>{money(dish.price)}</b>
        <button type="button" onClick={() => onAdd(dish)} disabled={adding} aria-label={`Add ${dish.name} to cart`}>
          {adding ? 'Adding…' : added ? <><Check size={12} style={{ display: 'inline', verticalAlign: '-2px', marginRight: 3 }} />Added</> : 'Add'}
        </button>
      </div>
    </div>
  )
}

const RestaurantCard = memo(function RestaurantCard({ restaurant, onAddDish, selected, onToggleCompare }: { restaurant: Restaurant; onAddDish: (dish: MenuDish, restaurantName: string) => Promise<void>; selected: boolean; onToggleCompare: (id: string) => void }) {
  const [menu, setMenu] = useState<MenuResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [addingDishId, setAddingDishId] = useState('')
  const [addedDishId, setAddedDishId] = useState('')
  const [reasonsOpen, setReasonsOpen] = useState(false)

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
    try {
      await onAddDish(dish, restaurant.name)
      setAddedDishId(dish.id)
      window.setTimeout(() => setAddedDishId((current) => current === dish.id ? '' : current), 1600)
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not add this dish.') }
    finally { setAddingDishId('') }
  }

  return (
    <Tilt3DCard maxTilt={4.5} disabled={Boolean(menu)} className={menu ? 'expanded' : ''}>
      <article className={`restaurant-result-card ${menu ? 'expanded' : ''}`}>
      <div className="restaurant-result-media">
        <img
          src={cuisineImage(restaurant.cuisine, restaurant.id)}
          alt={`${restaurant.cuisine} cuisine ambience`}
          loading="lazy"
          decoding="async"
          width={640}
          height={400}
        />
        <div className="restaurant-media-overlay">
          {typeof restaurant.is_open === 'boolean' && (
            <span className={`result-open ${restaurant.is_open ? 'open' : 'closed'}`}>
              <i />{restaurant.is_open ? 'Open' : 'Closed'}
            </span>
          )}
          {typeof restaurant.rating === 'number' && (
            <span className="result-rating-pill">
              <Star size={11} fill="currentColor" /> {restaurant.rating.toFixed(1)}
            </span>
          )}
        </div>
      </div>

      <div className="restaurant-result-body">
        <div className="restaurant-result-title">
          <h3>{restaurant.name}</h3>
        </div>
        <p className="restaurant-cuisine-line">{restaurant.cuisine}{restaurant.city ? ` · ${restaurant.city}` : ''}</p>
        <div className="restaurant-result-facts">
          {typeof restaurant.eta_minutes === 'number' && <span><Clock3 size={12} /> {restaurant.eta_minutes} min</span>}
          {restaurant.price_from !== undefined && <span>From {money(restaurant.price_from)}</span>}
          {typeof restaurant.eligible_dish_count === 'number' && (
            <span className="eligible-dish-count">{restaurant.eligible_dish_count} eligible dish{restaurant.eligible_dish_count === 1 ? '' : 'es'}</span>
          )}
        </div>

        <div className="restaurant-result-safe"><ShieldCheck size={13} /> Matches your saved food preferences</div>

        {restaurant.matching_dishes && restaurant.matching_dishes.length > 0 && (
          <div className="matching-dishes">
            {restaurant.matching_dishes.slice(0, 2).map((dish) => (
              <div className="matching-dish" key={dish.id}>
                <span><Utensils size={11} /> {dish.name}</span>
                <b>{money(dish.price)}</b>
                {dish.allergens?.length > 0 && <small>Contains {dish.allergens.join(', ')}</small>}
              </div>
            ))}
          </div>
        )}

        <div className="restaurant-card-meta-actions">
          {restaurant.recommendation_reasons?.length ? (
            <button className="recommendation-toggle" type="button" onClick={() => setReasonsOpen((open) => !open)} aria-expanded={reasonsOpen}>
              {reasonsOpen ? <ChevronUp size={13} /> : <ChevronDown size={13} />} Why recommended?
            </button>
          ) : <span />}
          <label className="compare-select">
            <input type="checkbox" checked={selected} onChange={() => onToggleCompare(restaurant.id)} /> Compare
          </label>
        </div>

        {reasonsOpen && (
          <div className="recommendation-reasons">
            {restaurant.recommendation_reasons?.slice(0, 4).map((reason) => (
              <span key={reason.code}><ShieldCheck size={12} /> {reason.label}</span>
            ))}
          </div>
        )}

        <button className="explore-menu-button" onClick={() => void toggleMenu()} disabled={loading}>
          {loading ? 'Loading menu…' : menu ? 'Hide menu' : 'View menu'}
          {!loading && <span aria-hidden="true">{menu ? '−' : '+'}</span>}
        </button>

        {error && <p className="restaurant-result-error" role="alert">{error} <button onClick={() => void loadMenu()}>Try again</button></p>}

        {menu && (
          <section className="restaurant-menu-results" aria-label={`Menu for ${restaurant.name}`}>
            <div className="menu-result-heading">
              <strong>{menu.restaurant?.name ?? restaurant.name} menu</strong>
              <span>{menu.dishes.length} compatible dish{menu.dishes.length === 1 ? '' : 'es'}</span>
            </div>
            {menu.dishes.length ? (
              <div className="menu-dishes-grid">
                {menu.dishes.slice(0, 8).map((dish) => (
                  <MenuDishCard
                    key={dish.id}
                    dish={dish}
                    onAdd={(item) => void addDish(item)}
                    adding={addingDishId === dish.id}
                    added={addedDishId === dish.id}
                  />
                ))}
              </div>
            ) : <p className="text-xs text-muted-foreground">No compatible dishes were returned for your saved profile.</p>}
          </section>
        )}
      </div>
      </article>
    </Tilt3DCard>
  )
})

export const RestaurantResults = memo(function RestaurantResults({ toolCalls, onAddDish }: { toolCalls: ToolCall[]; onAddDish: (dish: MenuDish, restaurantName: string) => Promise<void> }) {
  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [comparisonItems, setComparisonItems] = useState<RestaurantComparisonType[]>([])
  const [comparisonOpen, setComparisonOpen] = useState(false)
  const [alternativeResult, setAlternativeResult] = useState<AlternativeResult | null>(null)
  const [alternativeRestaurants, setAlternativeRestaurants] = useState<Restaurant[]>([])
  const [chosenMenu, setChosenMenu] = useState<MenuResponse | null>(null)
  const [alternativeLoadingId, setAlternativeLoadingId] = useState('')
  const [alternativeError, setAlternativeError] = useState('')

  function toggleCompare(id: string) {
    setSelectedIds((current) => current.includes(id) ? current.filter((item) => item !== id) : current.length < 3 ? [...current, id] : current)
  }
  async function openComparison() {
    if (!selectedIds.length) return
    try {
      const result = await apiJson<{ items: RestaurantComparisonType[] }>('/api/genie/restaurants/compare', { method: 'POST', body: JSON.stringify({ restaurant_ids: selectedIds }) })
      setComparisonItems(result.items)
      setComparisonOpen(true)
    } catch {
      setComparisonOpen(false)
    }
  }
  async function chooseAlternative(alternative: SearchAlternative) {
    if (alternativeLoadingId) return
    setAlternativeLoadingId(alternative.id)
    setAlternativeError('')
    const operationId = crypto.randomUUID()
    try {
      const result = await apiJson<{ has_results: boolean; restaurants: Restaurant[]; alternatives: AlternativeResult }>('/api/genie/alternatives/search', {
        method: 'POST',
        body: JSON.stringify({
          message: 'Find alternatives',
          max_budget: alternative.type === 'TEMPORARY_BUDGET' ? alternative.proposed_value : undefined,
          operation_id: operationId,
        }),
      })
      setSelectedIds([])
      setComparisonItems([])
      setComparisonOpen(false)
      setChosenMenu(null)
      setAlternativeResult(result.alternatives)
      setAlternativeRestaurants(result.restaurants)
    } catch {
      setAlternativeError('Could not run this search. Your saved restrictions are unchanged.')
    } finally {
      setAlternativeLoadingId('')
    }
  }

  const latestSearchIndex = toolCalls.map((call) => call.name).lastIndexOf('search_restaurants')
  const scopedCalls = toolCalls.filter((call, index) => call.name !== 'search_restaurants' || index === latestSearchIndex)
  const blocks = scopedCalls.filter((call) => call.status === 'success' && ['search_restaurants', 'get_menu'].includes(call.name)).map((call) => ({ call, result: resultFor(call) })).filter((item) => item.result)

  return (
    <div className="structured-tool-results">
      {blocks.map(({ call, result }, index) => {
        if (call.name === 'search_restaurants') {
          const restaurants = alternativeRestaurants.length
            ? alternativeRestaurants
            : (Array.isArray(result?.restaurants) ? result.restaurants as Restaurant[] : [])
          if (!restaurants.length) {
            const alternatives = alternativeResult ?? (isRecord(result?.alternatives) ? result.alternatives as unknown as AlternativeResult : null)
            return (
              <section className="restaurant-results" aria-label="Restaurant recommendations" key={`${call.operation_id ?? call.id ?? call.name}-${index}`}>
                <AlternativeSuggestions result={alternatives} onChoose={chooseAlternative} loadingId={alternativeLoadingId} error={alternativeError} />
              </section>
            )
          }
          return (
            <section className="restaurant-results" aria-label="Restaurant recommendations" key={`${call.operation_id ?? call.id ?? call.name}-${index}`}>
              <div className="restaurant-results-heading">
                <strong>{restaurants.length} restaurant{restaurants.length === 1 ? '' : 's'} to explore</strong>
                <span><MapPin size={12} /> Based on your profile</span>
              </div>
              {selectedIds.length > 0 && (
                <div className="comparison-toolbar">
                  <span>{selectedIds.length} selected</span>
                  <button type="button" onClick={() => void openComparison()} disabled={!selectedIds.length}>Compare selected</button>
                  <button type="button" onClick={() => setSelectedIds([])}>Clear</button>
                </div>
              )}
              {comparisonOpen && (
                <RestaurantComparison
                  items={comparisonItems}
                  onClose={() => setComparisonOpen(false)}
                  onRemove={(id) => {
                    setSelectedIds((current) => current.filter((item) => item !== id))
                    setComparisonItems((current) => current.filter((item) => item.restaurant_id !== id))
                  }}
                  onChoose={(restaurantId) => {
                    setComparisonOpen(false)
                    void apiJson<MenuResponse>(`/api/genie/restaurants/${encodeURIComponent(restaurantId)}/menu`).then(setChosenMenu).catch(() => setChosenMenu(null))
                  }}
                />
              )}
              {chosenMenu && (
                <section className="restaurant-menu-results" aria-label="Chosen restaurant menu">
                  <div className="menu-result-heading">
                    <strong>{chosenMenu.restaurant?.name ?? 'Restaurant'} menu</strong>
                    <span>{chosenMenu.dishes.length} compatible dishes</span>
                  </div>
                  <div className="menu-dishes-grid">
                    {chosenMenu.dishes.map((dish) => (
                      <MenuDishCard key={dish.id} dish={dish} onAdd={(item) => void onAddDish(item, chosenMenu.restaurant?.name ?? 'Restaurant')} adding={false} />
                    ))}
                  </div>
                </section>
              )}
              <div className="restaurant-cards-grid">
                {restaurants.map((restaurant) => (
                  <RestaurantCard key={restaurant.id} restaurant={restaurant} onAddDish={onAddDish} selected={selectedIds.includes(restaurant.id)} onToggleCompare={toggleCompare} />
                ))}
              </div>
            </section>
          )
        }
        const dishes = Array.isArray(result?.dishes) ? result.dishes as MenuDish[] : []
        if (!dishes.length) return null
        const restaurant = isRecord(result?.restaurant) ? result.restaurant : undefined
        return (
          <section className="inline-menu-results" aria-label="Menu results" key={`${call.operation_id ?? call.id ?? call.name}-${index}`}>
            <div className="restaurant-results-heading">
              <strong>{typeof restaurant?.name === 'string' ? restaurant.name : 'Menu'} · matching dishes</strong>
              <span>{dishes.length} items</span>
            </div>
            <div className="menu-dishes-grid">
              {dishes.slice(0, 8).map((dish) => (
                <MenuDishCard key={dish.id} dish={dish} onAdd={(item) => void onAddDish(item, typeof restaurant?.name === 'string' ? restaurant.name : 'Restaurant')} adding={false} />
              ))}
            </div>
          </section>
        )
      })}
    </div>
  )
})
