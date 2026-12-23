import { fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { RestaurantResults } from './RestaurantResults'
import { apiJson } from './api'

vi.mock('./api', () => ({ apiJson: vi.fn() }))

const searchCall = {
  name: 'search_restaurants', status: 'success' as const,
  result: { ok: true, restaurants: [{ id: 'r1', name: 'Dosa House', cuisine: 'South Indian', city: 'Delhi', rating: 4.7, eta_minutes: 24, price_from: 90, is_open: true, matching_dishes: [{ id: 'd1', name: 'Masala Dosa', price: 120, veg_type: 'veg', jain_friendly: false, allergens: ['dairy'], prep_minutes: 15 }] }] },
}

describe('RestaurantResults', () => {
  beforeEach(() => vi.mocked(apiJson).mockResolvedValue({ restaurant: { name: 'Dosa House' }, dishes: [{ id: 'd1', name: 'Plain Dosa', price: 90, veg_type: 'veg', jain_friendly: true, allergens: [], prep_minutes: 12 }] }))
  it('renders restaurant facts and matching dish details from the tool result', () => {
    render(<RestaurantResults toolCalls={[searchCall]} />)
    expect(screen.getByRole('heading', { name: 'Dosa House' })).toBeInTheDocument()
    expect(screen.getByText('4.7')).toBeInTheDocument()
    expect(screen.getByText('Masala Dosa')).toBeInTheDocument()
    expect(screen.getByText('Contains dairy')).toBeInTheDocument()
  })
  it('loads a restaurant menu on demand', async () => {
    render(<RestaurantResults toolCalls={[searchCall]} />)
    fireEvent.click(screen.getByRole('button', { name: /explore menu/i }))
    expect(await screen.findByText('Plain Dosa')).toBeInTheDocument()
    expect(apiJson).toHaveBeenCalledWith('/api/genie/restaurants/r1/menu')
  })
})
