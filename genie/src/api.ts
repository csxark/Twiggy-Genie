const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim().replace(/\/$/, '') ?? ''

export function apiUrl(path: string): string {
  return `${apiBaseUrl}${path.startsWith('/') ? path : `/${path}`}`
}

export async function apiJson<T>(path: string, init: RequestInit = {}, timeoutMs = 30_000): Promise<T> {
  const timeout = AbortSignal.timeout(timeoutMs)
  const signal = init.signal ? AbortSignal.any([init.signal, timeout]) : timeout
  const response = await fetch(apiUrl(path), {
    credentials: 'include',
    ...init,
    signal,
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...(init.headers ?? {}) },
  })
  if (!response.ok) {
    const body = await response.json().catch(() => ({})) as { detail?: { message?: string } | string; error?: { message?: string } }
    const message = typeof body.detail === 'object' ? body.detail?.message : body.detail
    throw new Error(message ?? body.error?.message ?? `Request failed (${response.status})`)
  }
  return response.json() as Promise<T>
}
