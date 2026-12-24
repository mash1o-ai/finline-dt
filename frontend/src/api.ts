export type Session = { id: string; username: string; csrf_token: string }

// A channel never receives its own messages. Share this instance within the tab.
export const sessionChanges = typeof window !== 'undefined' && typeof BroadcastChannel !== 'undefined'
  ? new BroadcastChannel('finlife-session') : null

export const recordChanges = typeof window !== 'undefined' && typeof BroadcastChannel !== 'undefined'
  ? new BroadcastChannel('finlife-records') : null

export class ApiError extends Error {
  constructor(public readonly status: number, message: string) {
    super(message)
  }
}

export class SessionError extends ApiError {}

export async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch('/api/v1' + path, options)
  if (!response.ok) {
    const error = await response.json()
    const Failure = response.status === 401 && (path !== '/auth/session' || options?.method === 'DELETE')
      ? SessionError
      : ApiError
    throw new Failure(response.status, error.message + ' · Reference ' + error.request_id)
  }
  if (path === '/auth/session' || path === '/me/deletion-request/execute') {
    sessionChanges?.postMessage('changed')
  } else if (response.status !== 204 && path === '/loan-plans' && !(await response.clone().json()).instrument_id) {
    // A schedule preview changes no records.
  } else if (options?.method && options.method !== 'GET' && !path.endsWith('/questions') && !path.endsWith('/search') && !path.endsWith('/compare') && !path.endsWith('/plan') && !path.includes('preview') &&
      !((path === '/documents/portfolio' || path === '/documents/payroll') && options.body instanceof FormData && !options.body.has('approval')) &&
      path !== '/quotes/refresh' && !path.includes('materialize') && typeof BroadcastChannel !== 'undefined') {
    recordChanges?.postMessage(path==='/me/finances/reset'?'ledger-reset':'refresh')
  }
  return response.status === 204 ? undefined as T : response.json()
}
