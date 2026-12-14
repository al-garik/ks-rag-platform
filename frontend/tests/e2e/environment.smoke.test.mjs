import assert from 'node:assert/strict'
import { test } from 'node:test'

const FRONTEND_ORIGIN = 'http://127.0.0.1:5174'
const RETRIES = 20
const RETRY_DELAY_MS = 500

async function fetchWithRetry(url) {
  let lastError
  for (let attempt = 0; attempt < RETRIES; attempt += 1) {
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(5000) })
      if (response.ok) {
        return response
      }
      lastError = new Error(`HTTP ${response.status} from ${url}`)
    } catch (error) {
      lastError = error
    }
    await new Promise((resolve) => setTimeout(resolve, RETRY_DELAY_MS))
  }
  throw lastError
}

test('isolated test frontend serves the environment page on fixed port 5174', async () => {
  const response = await fetchWithRetry(`${FRONTEND_ORIGIN}/`)
  assert.match(response.headers.get('content-type') ?? '', /text\/html/)
  const html = await response.text()
  assert.match(html, /Environment status/)
  assert.match(html, /\/frontend\/src\/main\.tsx/)
})

test('same-origin /api proxy reaches the isolated test backend health route', async () => {
  const response = await fetchWithRetry(`${FRONTEND_ORIGIN}/api/healthz`)
  assert.match(response.headers.get('content-type') ?? '', /application\/json/)
  assert.deepEqual(await response.json(), { status: 'ok' })
})

test('isolated test backend is ready on its explicitly migrated PostgreSQL fixture', async () => {
  const response = await fetchWithRetry(`${FRONTEND_ORIGIN}/api/readyz`)
  assert.deepEqual(await response.json(), { status: 'ready' })
})
