import { useCallback, useEffect, useRef, useState } from 'react'

type HealthState =
  | { kind: 'loading' }
  | { kind: 'ok' }
  | { kind: 'error'; message: string }

const HEALTH_TIMEOUT_MS = 10_000

async function fetchHealth(signal: AbortSignal, timedOut: () => boolean): Promise<HealthState> {
  try {
    const response = await fetch('/api/healthz', { signal })
    if (!response.ok) {
      return { kind: 'error', message: `Backend responded with HTTP ${response.status}.` }
    }
    const body: unknown = await response.json()
    if (
      typeof body === 'object' &&
      body !== null &&
      'status' in body &&
      (body as { status: unknown }).status === 'ok'
    ) {
      return { kind: 'ok' }
    }
    return { kind: 'error', message: 'Backend returned an unexpected health payload.' }
  } catch {
    if (signal.aborted) {
      if (timedOut()) {
        return { kind: 'error', message: 'Backend health check timed out after 10 seconds.' }
      }
      return { kind: 'loading' }
    }
    return { kind: 'error', message: 'Backend is not reachable.' }
  }
}

export function App() {
  const [health, setHealth] = useState<HealthState>({ kind: 'loading' })
  const activeRequest = useRef<AbortController | null>(null)
  const requestId = useRef(0)
  const environment = import.meta.env.MODE === 'test' ? 'Isolated test' : 'Development'

  const refresh = useCallback(() => {
    activeRequest.current?.abort()
    const controller = new AbortController()
    activeRequest.current = controller
    const currentRequest = ++requestId.current
    let timedOut = false
    const timeoutId = window.setTimeout(() => {
      timedOut = true
      controller.abort()
    }, HEALTH_TIMEOUT_MS)
    setHealth({ kind: 'loading' })
    void fetchHealth(controller.signal, () => timedOut).then((state) => {
      if (currentRequest === requestId.current && (!controller.signal.aborted || timedOut)) {
        setHealth(state)
      }
    }).finally(() => window.clearTimeout(timeoutId))
    return controller
  }, [])

  useEffect(() => {
    const controller = refresh()
    return () => controller.abort()
  }, [refresh])

  return (
    <main className="status-page">
      <h1>Environment status</h1>
      <p className="subtitle">
        Knowledge &amp; Research Platform — managed development environment. No product
        features are enabled yet.
      </p>
      <dl className="status-list">
        <div className="status-row">
          <dt>Environment</dt>
          <dd>{environment}</dd>
        </div>
        <div className="status-row">
          <dt>Backend health</dt>
          <dd role="status" aria-live="polite" data-health={health.kind}>
            {health.kind === 'loading' && <span className="badge badge-pending">Checking…</span>}
            {health.kind === 'ok' && <span className="badge badge-ok">OK</span>}
            {health.kind === 'error' && (
              <span className="badge badge-error">Unavailable — {health.message}</span>
            )}
          </dd>
        </div>
      </dl>
      <button type="button" className="refresh" onClick={() => refresh()}>
        Re-check backend health
      </button>
    </main>
  )
}
