import { describe, expect, it } from 'vitest'
import { consumeSseStream, splitSseBuffer } from './stream'

describe('SSE stream handling', () => {
  it('parses CRLF frames, multiline data, and incomplete trailing frames', () => {
    expect(splitSseBuffer('event: token\r\ndata: first\r\ndata: second\r\n\r\nevent: done\r\ndata: {}')).toEqual({ events: [{ event: 'token', data: 'first\nsecond' }], rest: 'event: done\r\ndata: {}' })
  })
  it('delivers frames split across byte chunks and flushes a final frame', async () => {
    const encoder = new TextEncoder()
    const bytes = encoder.encode('event: token\ndata: {"text":"hi"}\n\nevent: done\ndata: {}')
    const stream = new ReadableStream<Uint8Array>({ start(controller) { controller.enqueue(bytes.slice(0, 17)); controller.enqueue(bytes.slice(17)); controller.close() } })
    const events: string[] = []
    await consumeSseStream(stream, (event) => events.push(`${event.event}:${event.data}`), new AbortController().signal)
    expect(events).toEqual(['token:{"text":"hi"}', 'done:{}'])
  })
  it('cancels the reader when event handling fails', async () => {
    let cancelled = false
    const stream = new ReadableStream<Uint8Array>({ pull(controller) { controller.enqueue(new TextEncoder().encode('data: x\n\n')) }, cancel() { cancelled = true } })
    await expect(consumeSseStream(stream, () => { throw new Error('render failed') }, new AbortController().signal)).rejects.toThrow('render failed')
    expect(cancelled).toBe(true)
  })
  it('cancels and releases the reader when the request signal is aborted', async () => {
    let cancelled = false
    const stream = new ReadableStream<Uint8Array>({
      start(controller) { controller.enqueue(new TextEncoder().encode('event: token\ndata: a\n\n')) },
      cancel() { cancelled = true },
    })
    const controller = new AbortController()
    await consumeSseStream(stream, () => controller.abort('user stop'), controller.signal)
    expect(cancelled).toBe(true)
  })
})
