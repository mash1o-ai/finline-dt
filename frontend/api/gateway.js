import { Readable } from 'node:stream'
import { pipeline } from 'node:stream/promises'

const paths = /^(?:v1\/[a-zA-Z0-9._~/-]+|docs(?:-assets\/[a-zA-Z0-9._~/-]+)?|openapi\.json)$/
const methods = new Set(['GET', 'HEAD', 'POST', 'PUT', 'PATCH', 'DELETE'])
const upstreamHeaders = ['origin', 'content-type', 'x-csrf-token', 'idempotency-key']
const responseHeaders = ['content-type', 'content-disposition', 'x-request-id']

export function createGateway({ backendOrigin, gatewaySecret, fetchUpstream = fetch }) {
  let origin
  try {
    const url = new URL(backendOrigin)
    if (url.protocol === 'https:' && url.href === url.origin + '/' && !url.username && !url.password) origin = url.origin
  } catch {
    // Configuration errors are reported without disclosing the upstream URL or credentials.
  }

  return async function gateway(req, res) {
    res.setHeader('cache-control', 'no-store')
    const path = req.query._finlife_route
    if (typeof path !== 'string' || !paths.test(path) || path.split('/').some(segment => !segment || segment === '.' || segment === '..')) {
      return res.status(404).json({ message: 'API route not available' })
    }
    if (!methods.has(req.method)) {
      res.setHeader('allow', [...methods].join(', '))
      return res.status(405).json({ message: 'Method not allowed' })
    }
    if (!origin || !gatewaySecret || gatewaySecret.length < 32) {
      return res.status(503).json({ message: 'Demo backend is not configured' })
    }

    const url = new URL('/api/' + path, origin)
    for (const [name, value] of Object.entries(req.query)) {
      if (name === '_finlife_route') continue
      for (const field of Array.isArray(value) ? value : [value]) url.searchParams.append(name, field)
    }
    const headers = new Headers({ 'x-finlife-gateway': gatewaySecret })
    for (const key of upstreamHeaders) {
      const value = req.headers[key]
      if (typeof value === 'string') headers.set(key, value)
    }
    const session = req.headers.cookie?.split(';').map(cookie => cookie.trim())
      .find(cookie => cookie.startsWith('__Host-finlife='))
    if (session) headers.set('cookie', session)

    let upstream
    try {
      const canSendBody = req.method !== 'GET' && req.method !== 'HEAD'
      const body = canSendBody && req.body != null
        ? typeof req.body === 'string' || Buffer.isBuffer(req.body) ? req.body : JSON.stringify(req.body)
        : undefined
      upstream = await fetchUpstream(url, {
        method: req.method, headers, body, redirect: 'error', signal: AbortSignal.timeout(15_000),
      })
    } catch {
      return res.status(502).json({ message: 'Demo backend is unavailable' })
    }

    for (const key of responseHeaders) {
      const value = upstream.headers.get(key)
      if (value) res.setHeader(key, value)
    }
    const cookies = upstream.headers.getSetCookie().filter(cookie => cookie.startsWith('__Host-finlife='))
    if (cookies.length) res.setHeader('set-cookie', cookies)
    res.status(upstream.status)
    if (upstream.body) await pipeline(Readable.fromWeb(upstream.body), res)
    else res.end()
  }
}

export default createGateway({
  backendOrigin: process.env.FINLIFE_BACKEND_ORIGIN,
  gatewaySecret: process.env.FINLIFE_GATEWAY_SECRET,
})
