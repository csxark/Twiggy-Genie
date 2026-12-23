import { fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { RestaurantResults } from './RestaurantResults'
import { apiJson } from './api'

vi.mock('./api', () => ({ apiJson: vi.fn() }))

const searchCall = {
  name: 'search_restaurants', status: 'success' as const,
  result: { ok: true, restaurants: [{ id: 'r1', name: 'Dosa House', cuisine: 'South Indian', city: 'Delhi', rating: 4.7, eta_minutes: 24, price_from: 90, is_open: true, eligible_dish_count: 1, recommendation_reasons: [{ code: 'DIET_MATCH', label: 'Verified vegetarian-compatible dishes', verified: true }], matching_dishes: [{ id: 'd1', name: 'Masala Dosa', price: 120, veg_type: 'veg', jain_friendly: false, allergens: ['dairy'], prep_minutes: 15 }] }] },
}
const addDish = vi.fn(async () => undefined)

describe('RestaurantResults', () => {
  beforeEach(() => vi.mocked(apiJson).mockResolvedValue({ restaurant: { name: 'Dosa House' }, dishes: [{ id: 'd1', name: 'Plain Dosa', price: 90, veg_type: 'veg', jain_friendly: true, allergens: [], prep_minutes: 12 }] }))
  it('renders restaurant facts and matching dish details from the tool result', () => {
    render(<RestaurantResults toolCalls={[searchCall]} onAddDish={addDish} />)
    expect(screen.getByRole('heading', { name: 'Dosa House' })).toBeInTheDocument()
    expect(screen.getByText('4.7')).toBeInTheDocument()
    expect(screen.getByText('Masala Dosa')).toBeInTheDocument()
    expect(screen.getByText('Contains dairy')).toBeInTheDocument()
  })
  it('loads a restaurant menu on demand', async () => {
    render(<RestaurantResults toolCalls={[searchCall]} onAddDish={addDish} />)
    fireEvent.click(screen.getByRole('button', { name: /view menu/i }))
    expect(await screen.findByText('Plain Dosa')).toBeInTheDocument()
    expect(apiJson).toHaveBeenCalledWith('/api/genie/restaurants/r1/menu')
  })
  it('adds an eligible dish from the live menu to the cart callback', async () => {
    render(<RestaurantResults toolCalls={[searchCall]} onAddDish={addDish} />)
    fireEvent.click(screen.getByRole('button', { name: /view menu/i }))
    fireEvent.click(await screen.findByRole('button', { name: /add plain dosa to cart/i }))
    expect(addDish).toHaveBeenCalledWith(expect.objectContaining({ id: 'd1', name: 'Plain Dosa' }), 'Dosa House')
  })
  it('uses only the latest search result for an operation and omits empty-result duplicates', () => {
    const { rerender } = render(<RestaurantResults onAddDish={addDish} toolCalls={[
      { name: 'search_restaurants', status: 'success', result: { ok: true, restaurants: [{ id: 'old', name: 'Stale Restaurant', cuisine: 'Old', city: 'Delhi' }] } },
      searchCall,
    ]} />)
    expect(screen.queryByRole('heading', { name: 'Stale Restaurant' })).not.toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Dosa House' })).toBeInTheDocument()
    rerender(<RestaurantResults onAddDish={addDish} toolCalls={[{ name: 'search_restaurants', status: 'success', result: { ok: true, restaurants: [] } }]} />)
    expect(screen.queryByText(/no restaurants matched/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/restaurants to explore/i)).not.toBeInTheDocument()
  })
  it('shows verified recommendation reasons and compare selection', () => {
    render(<RestaurantResults toolCalls={[searchCall]} onAddDish={addDish} />)
    fireEvent.click(screen.getByRole('button', { name: /why recommended/i }))
    expect(screen.getByText('Verified vegetarian-compatible dishes')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('checkbox', { name: /compare/i }))
    expect(screen.getByText('1 selected')).toBeInTheDocument()
  })
})
