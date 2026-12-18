import assert from 'node:assert/strict'
import { Writable } from 'node:stream'
import test from 'node:test'

import { createGateway } from '../api/gateway.js'

const secret = 'synthetic-shared-secret-for-test-only'
const backendOrigin = 'https://backend.example'

function response() {
  const stream = new Writable({ write(chunk, _encoding, done) { stream.content += chunk.toString(); done() } })
  stream.content = ''
  stream.headers = {}
  stream.setHeader = (key, value) => { stream.headers[key] = value }
  stream.status = code => { stream.statusCode = code; return stream }
  stream.json = value => stream.end(JSON.stringify(value))
  return stream
}

test('gateway relays the session and query only to the fixed HTTPS origin', async () => {
  const gateway = createGateway({ backendOrigin, gatewaySecret: secret, fetchUpstream: async (url, options) => {
    assert.equal(url.href, 'https://backend.example/api/v1/forecast?horizon_days=90')
    assert.equal(options.headers.get('cookie'), '__Host-finlife=synthetic')
    assert.equal(options.headers.get('x-finlife-gateway'), secret)
    assert.equal(options.headers.get('origin'), 'https://demo.example')
    assert.equal(options.headers.get('authorization'), null)
    assert.equal(options.redirect, 'error')
    return new Response('{"ok":true}', { headers: {
      'set-cookie': '__Host-finlife=updated; Secure; Path=/',
      'content-type': 'application/json',
    } })
  } })
  const output = response()
  await gateway({ method: 'GET', query: { _finlife_route: 'v1/forecast', horizon_days: '90' },
    headers: { cookie: 'vercel_private=ignore; __Host-finlife=synthetic', origin: 'https://demo.example',
      authorization: 'Bearer not-for-backend', 'x-finlife-gateway': 'spoof' } }, output)
  assert.equal(output.statusCode, 200)
  assert.deepEqual(output.headers['set-cookie'], ['__Host-finlife=updated; Secure; Path=/'])
  assert.equal(output.headers['cache-control'], 'no-store')
  assert.equal(output.content, '{"ok":true}')
})

test('gateway rejects path escapes and missing configuration without an upstream request', async () => {
  const fetchUpstream = () => assert.fail('No upstream connection expected')
  const gateway = createGateway({ backendOrigin, gatewaySecret: secret, fetchUpstream })
  const notFound = response()
  await gateway({ method: 'GET', query: { _finlife_route: 'v1/../../outside' }, headers: {} }, notFound)
  assert.equal(notFound.statusCode, 404)
  const unavailable = response()
  await createGateway({ backendOrigin: 'http://backend.example', gatewaySecret: secret, fetchUpstream })(
    { method: 'GET', query: { _finlife_route: 'v1/health' }, headers: {} }, unavailable)
  assert.equal(unavailable.statusCode, 503)
})
