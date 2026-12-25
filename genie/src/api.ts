const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim().replace(/\/$/, '') ?? ''

export class ApiRequestError extends Error {
  readonly status: number
  readonly code?: string
  readonly details?: unknown
  constructor(message: string, status: number, code?: string, details?: unknown) {
    super(message)
    this.name = 'ApiRequestError'
    this.status = status
    this.code = code
    this.details = details
  }
}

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
    const detail = typeof body.detail === 'object' && body.detail !== null ? body.detail as { code?: string; details?: unknown } : undefined
    const resolvedMessage = message ?? body.error?.message ?? `Request failed (${response.status})`
    if (
      response.status === 401 &&
      !path.startsWith('/api/genie/auth/login') &&
      !path.startsWith('/api/genie/auth/signup') &&
      !path.startsWith('/api/genie/auth/me')
    ) {
      window.dispatchEvent(new CustomEvent('genie:unauthorized', { detail: resolvedMessage }))
    }
    throw new ApiRequestError(resolvedMessage, response.status, detail?.code, detail?.details)
  }
  return response.json() as Promise<T>
}
