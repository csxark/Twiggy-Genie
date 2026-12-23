import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import OrderTimeline from './OrderTimeline'

describe('OrderTimeline', () => {
  it('renders only persisted and applicable timeline states', () => {
    render(<OrderTimeline order={{
      id: 12,
      status: 'PREPARING',
      total: 500,
      created_at: '2026-12-24T00:00:00Z',
      items: [],
      events: [
        { status: 'PLACED', created_at: '2026-12-24T00:00:00Z' },
        { status: 'ACCEPTED', created_at: '2026-12-24T00:01:00Z' },
        { status: 'PREPARING', created_at: '2026-12-24T00:02:00Z' },
      ],
    }} />)
    expect(screen.getByText('Order placed')).toBeInTheDocument()
    expect(screen.getByText('Preparing')).toBeInTheDocument()
  })
})
