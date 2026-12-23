export type SseEvent = { event: string; data: string }

export function splitSseBuffer(buffer: string, flush = false): { events: SseEvent[]; rest: string } {
  const frames = buffer.split(/\r?\n\r?\n/)
  const rest = flush ? '' : frames.pop() ?? ''
  const complete = flush ? frames.filter((frame) => frame.trim()) : frames
  const events: SseEvent[] = []
  for (const frame of complete) {
    let event = 'message'
    const data: string[] = []
    for (const line of frame.split(/\r?\n/)) {
      if (!line || line.startsWith(':')) continue
      const colon = line.indexOf(':')
      const field = colon < 0 ? line : line.slice(0, colon)
      const value = colon < 0 ? '' : line.slice(colon + 1).replace(/^ /, '')
      if (field === 'event') event = value
      if (field === 'data') data.push(value)
    }
    if (data.length) events.push({ event, data: data.join('\n') })
  }
  return { events, rest }
}

export async function consumeSseStream(body: ReadableStream<Uint8Array>, onEvent: (event: SseEvent) => void, signal: AbortSignal): Promise<void> {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  const cancelReader = () => { void reader.cancel(signal.reason).catch(() => undefined) }
  if (signal.aborted) cancelReader()
  else signal.addEventListener('abort', cancelReader, { once: true })
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const parsed = splitSseBuffer(buffer)
      buffer = parsed.rest
      parsed.events.forEach(onEvent)
    }
    buffer += decoder.decode()
    splitSseBuffer(buffer, true).events.forEach(onEvent)
  } finally {
    signal.removeEventListener('abort', cancelReader)
    await reader.cancel(signal.aborted ? signal.reason : undefined).catch(() => undefined)
    reader.releaseLock()
  }
}
