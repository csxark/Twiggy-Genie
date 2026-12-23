import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiJson } from './api'

afterEach(() => vi.unstubAllGlobals())

describe('apiJson', () => {
  it('includes cookies and returns successful JSON', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ ok: true }), { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    await expect(apiJson('/api/genie/profile')).resolves.toEqual({ ok: true })
    expect(fetchMock).toHaveBeenCalledWith('/api/genie/profile', expect.objectContaining({ credentials: 'include', signal: expect.any(AbortSignal) }))
  })
  it('converts structured API errors to safe user-facing errors', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: { message: 'Session expired.' } }), { status: 401 })))
    await expect(apiJson('/api/genie/profile')).rejects.toThrow('Session expired.')
  })
})
