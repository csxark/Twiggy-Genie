import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import ToolActivity from './ToolActivity'

describe('ToolActivity', () => {
  it('renders friendly names and sanitized completion duration', () => {
    render(<ToolActivity tools={[
      { name: 'search_restaurants', status: 'success', summary: 'Found 3 restaurants', duration_ms: 1250 },
      { name: 'add_to_cart', status: 'failed', summary: 'Dish unavailable' },
    ]} />)
    expect(screen.getByText('Searching restaurants')).toBeInTheDocument()
    expect(screen.getByText('Updating your cart')).toBeInTheDocument()
    expect(screen.getByText('1.3s')).toBeInTheDocument()
  })
})
