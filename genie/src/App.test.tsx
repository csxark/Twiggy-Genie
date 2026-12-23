import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'

afterEach(() => {
  window.history.replaceState({}, '', '/')
  vi.unstubAllGlobals()
})

describe('App request lifecycle', () => {
  function authenticatedResponses(requests: string[]) {
    return vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input)
      requests.push(path)
      if (path.endsWith('/api/genie/auth/me')) {
        return Promise.resolve(new Response(JSON.stringify({ user_id: 1, email: 'test@example.com', name: 'Test', city: 'Delhi', diet: 'veg', allergens: [], default_budget: null }), { status: 200 }))
      }
      if (path.endsWith('/api/genie/conversations')) {
        return Promise.resolve(new Response(JSON.stringify({ conversations: [
          { id: 'c1', title: 'First plan', messages: [], tool_calls: [] },
          { id: 'c2', title: 'Second plan', messages: [], tool_calls: [] },
        ], cart: { items: [], item_subtotal: 0, delivery_fee: 0, total: 0 } }), { status: 200 }))
      }
      if (path.endsWith('/api/genie/conversations/c2')) {
        return Promise.resolve(new Response(JSON.stringify({ id: 'c2', title: 'Second plan', messages: [{ role: 'assistant', text: 'Your saved second plan.', created_at: '2026-01-01T00:00:00Z' }], tool_calls: [], cart: { items: [{ dish_id: 'D1', name: 'Dosa', quantity: 1, unit_price: 160, subtotal: 160 }], item_subtotal: 160, delivery_fee: 10, total: 170 } }), { status: 200 }))
      }
      throw new Error(`Unexpected request: ${path} (${init?.method ?? 'GET'})`)
    })
  }

  it('prevents duplicate submissions while one streamed response is active', async () => {
    window.history.replaceState({}, '', '/app')
    const requests: string[] = []
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input)
      requests.push(path)
      if (path.endsWith('/api/genie/auth/me')) {
        return Promise.resolve(new Response(JSON.stringify({ user_id: 1, email: 'test@example.com', name: 'Test', city: 'Delhi', diet: 'veg', allergens: [], default_budget: null }), { status: 200 }))
      }
      if (path.endsWith('/api/genie/conversations')) {
        return Promise.resolve(new Response(JSON.stringify({ conversations: [{ id: 'c1', title: 'New conversation', messages: [], tool_calls: [] }], cart: { items: [], item_subtotal: 0, delivery_fee: 0, total: 0 } }), { status: 200 }))
      }
      if (path.endsWith('/api/genie/conversations/c1/chat')) {
        return new Promise<Response>((_resolve, reject) => init?.signal?.addEventListener('abort', () => reject(init.signal?.reason), { once: true }))
      }
      throw new Error(`Unexpected request: ${path}`)
    }))

    const view = render(<App />)
    const starter = await screen.findByRole('button', { name: /top rated/i })
    fireEvent.click(starter)
    fireEvent.click(starter)
    await waitFor(() => expect(requests.filter((path) => path.endsWith('/conversations/c1/chat'))).toHaveLength(1))
    view.unmount()
  })

  it('switches conversations and synchronizes the cart from the backend response', async () => {
    window.history.replaceState({}, '', '/app')
    const requests: string[] = []
    vi.stubGlobal('fetch', authenticatedResponses(requests))
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: /second plan/i }))
    expect(await screen.findByText('Your saved second plan.')).toBeInTheDocument()
    expect(await screen.findByText('₹170.00')).toBeInTheDocument()
    expect(requests).toContain('/api/genie/conversations/c2')
  })

  it('offers a jump-to-latest action when the user scrolls away from the bottom', async () => {
    window.history.replaceState({}, '', '/app')
    vi.stubGlobal('fetch', authenticatedResponses([]))
    render(<App />)
    await screen.findByRole('button', { name: /first plan/i })
    const scroll = document.querySelector('.chat-scroll') as HTMLDivElement
    Object.defineProperties(scroll, { scrollHeight: { configurable: true, value: 900 }, clientHeight: { configurable: true, value: 500 } })
    fireEvent.scroll(scroll)
    const jump = await screen.findByRole('button', { name: /jump to latest/i })
    fireEvent.click(jump)
    expect(scroll.scrollTop).toBe(900)
    expect(screen.queryByRole('button', { name: /jump to latest/i })).not.toBeInTheDocument()
  })

  it('renders My Orders as a dedicated route instead of a blocking dialog', async () => {
    window.history.replaceState({}, '', '/app/orders')
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL) => {
      const path = String(input)
      if (path.endsWith('/api/genie/auth/me')) {
        return Promise.resolve(new Response(JSON.stringify({ user_id: 1, email: 'test@example.com', name: 'Test', city: 'Delhi', diet: 'jain', allergens: ['peanut'], default_budget: 500 }), { status: 200 }))
      }
      if (path.endsWith('/api/genie/conversations')) {
        return Promise.resolve(new Response(JSON.stringify({ conversations: [{ id: 'c1', title: 'Food plan', messages: [], tool_calls: [] }], cart: { items: [], item_subtotal: 0, delivery_fee: 0, total: 0 } }), { status: 200 }))
      }
      if (path.endsWith('/api/genie/orders')) {
        return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }))
      }
      throw new Error(`Unexpected request: ${path}`)
    }))

    render(<App />)
    expect(await screen.findByRole('heading', { name: 'My orders' })).toBeInTheDocument()
    expect(await screen.findByText('No orders yet')).toBeInTheDocument()
    expect(document.querySelector('dialog')).not.toBeInTheDocument()
  })
})
