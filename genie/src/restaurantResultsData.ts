export type ToolCall = { id?: string; operation_id?: string; name: string; status: 'success' | 'failed' | 'running'; result?: unknown }

export const isRecord = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null

export function resultFor(call: ToolCall): Record<string, unknown> | null {
  return isRecord(call.result) && call.result.ok === true ? call.result : null
}

export function hasRestaurantSearch(toolCalls: ToolCall[]): boolean {
  const latest = [...toolCalls].reverse().find((call) => call.name === 'search_restaurants')
  return Boolean(latest && latest.status === 'success' && resultFor(latest))
}
