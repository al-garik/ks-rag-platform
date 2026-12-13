import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { useLocale, type Locale } from './locale'

export type HealthState =
  | { kind: 'loading' }
  | { kind: 'ok'; checkedAt: Date }
  | { kind: 'error'; message: string; checkedAt: Date }

export const HEALTH_DETAIL_ID = 'health-detail-panel'
const HEALTH_REQUEST_TIMEOUT_MS = 10_000

type HealthMessages = {
  checking: string
  responded: string
  failed: string
  lastCheck: string
  httpError: (status: number) => string
  invalidResponse: string
  networkError: string
  timeoutError: string
}

const healthCopy: Record<Locale, HealthMessages> = {
  ru: {
    checking: 'Проверяем ответ приложения…',
    responded: 'приложение ответило',
    failed: 'проверка недоступна',
    lastCheck: 'Последняя проверка',
    httpError: (status) => `Сервер вернул HTTP ${status}.`,
    invalidResponse: 'Сервер прислал неожиданный ответ.',
    networkError: 'Не удалось получить ответ от сервера.',
    timeoutError: 'Приложение не ответило за отведённое время.',
  },
  en: {
    checking: 'Checking application response…',
    responded: 'application responded',
    failed: 'check unavailable',
    lastCheck: 'Last check',
    httpError: (status) => `The server returned HTTP ${status}.`,
    invalidResponse: 'The server returned an unexpected response.',
    networkError: 'Could not receive a response from the server.',
    timeoutError: 'The application did not respond before the check timed out.',
  },
}

export function healthSummary(state: HealthState, locale: Locale): string {
  const text = healthCopy[locale]
  if (state.kind === 'loading') return text.checking
  const result = state.kind === 'ok' ? text.responded : text.failed
  return `${text.lastCheck}: ${result}`
}

export function formatCheckedAt(checkedAt: Date, locale: Locale): string {
  return new Intl.DateTimeFormat(locale === 'ru' ? 'ru-RU' : 'en-GB', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  }).format(checkedAt)
}

async function fetchHealth(signal: AbortSignal, locale: Locale): Promise<HealthState> {
  const text = healthCopy[locale]
  let response: Response
  try {
    response = await fetch('/api/healthz', { signal })
  } catch {
    if (signal.aborted) {
      if (signal.reason === 'timeout') {
        return { kind: 'error', message: text.timeoutError, checkedAt: new Date() }
      }
      return { kind: 'loading' }
    }
    return { kind: 'error', message: text.networkError, checkedAt: new Date() }
  }

  if (!response.ok) {
    return { kind: 'error', message: text.httpError(response.status), checkedAt: new Date() }
  }

  let body: unknown
  try {
    body = await response.json()
  } catch {
    if (signal.aborted) {
      if (signal.reason === 'timeout') {
        return { kind: 'error', message: text.timeoutError, checkedAt: new Date() }
      }
      return { kind: 'loading' }
    }
    return { kind: 'error', message: text.invalidResponse, checkedAt: new Date() }
  }

  if (
    typeof body === 'object' &&
    body !== null &&
    'status' in body &&
    (body as { status: unknown }).status === 'ok'
  ) {
    return { kind: 'ok', checkedAt: new Date() }
  }
  return { kind: 'error', message: text.invalidResponse, checkedAt: new Date() }
}

type HealthContextValue = {
  health: HealthState
  refresh: () => void
}

const HealthContext = createContext<HealthContextValue | null>(null)

export function HealthProvider({ children }: { children: ReactNode }) {
  const [health, setHealth] = useState<HealthState>({ kind: 'loading' })
  const activeRequest = useRef<AbortController | null>(null)
  const requestId = useRef(0)
  const { locale } = useLocale()

  const refresh = useCallback(() => {
    activeRequest.current?.abort()
    const controller = new AbortController()
    activeRequest.current = controller
    const currentRequest = ++requestId.current
    const timeoutId = window.setTimeout(
      () => controller.abort('timeout'),
      HEALTH_REQUEST_TIMEOUT_MS,
    )
    setHealth({ kind: 'loading' })
    void fetchHealth(controller.signal, locale).then((state) => {
      if (currentRequest === requestId.current && (!controller.signal.aborted || state.kind === 'error')) {
        setHealth(state)
      }
    }).finally(() => window.clearTimeout(timeoutId))
  }, [locale])

  useEffect(() => {
    refresh()
    return () => activeRequest.current?.abort()
  }, [refresh])

  return (
    <HealthContext.Provider value={{ health, refresh }}>
      {children}
    </HealthContext.Provider>
  )
}

export function useHealth() {
  const context = useContext(HealthContext)
  if (!context) {
    throw new Error('useHealth must be used within HealthProvider')
  }
  return context
}
