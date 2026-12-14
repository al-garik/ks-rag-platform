import assert from 'node:assert/strict'

// Infrastructure assertions are independent of the screen rendered by the Workbench.
export async function assertInfrastructure(origin) {
  const html = await fetch(`${origin}/`, { headers: { Accept: 'text/html' }, signal: AbortSignal.timeout(5000) })
  assert.equal(html.status, 200)
  assert.match(html.headers.get('content-type') ?? '', /text\/html/)
  assert.equal(html.headers.get('cache-control'), 'no-store')
  assert.equal(html.headers.get('referrer-policy'), 'no-referrer')
  assert.match(await html.text(), /\/frontend\/src\/start\.ts/)
  for (const [path, status] of [['healthz', 'ok'], ['readyz', 'ready']]) {
    const response = await fetch(`${origin}/api/${path}`, { signal: AbortSignal.timeout(5000) })
    assert.match(response.headers.get('content-type') ?? '', /application\/json/)
    assert.deepEqual(await response.json(), { status })
  }
  const fixture = await fetch(`${origin}/frontend/tests/e2e/zoom/manifest.json`, { signal: AbortSignal.timeout(5000) })
  assert.equal(fixture.status, 403)
  const denied = await fetch(`${origin}/api/identity/account`, { signal: AbortSignal.timeout(5000) })
  assert.equal(denied.status, 401)
  assert.equal(denied.headers.get('cache-control'), 'no-store')
}
