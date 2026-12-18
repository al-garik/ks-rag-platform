import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { IdentityError, type LinkChange, type LinkReceipt, type Snapshot } from '../identity/api'
import type { Message } from '../shared/locale'

export type LinkProps = { snapshot: Snapshot; verify: () => Promise<void>; reauthenticate: (password: string) => Promise<void>;
  change: (command: LinkChange) => Promise<LinkReceipt | undefined> }

export function useLinkRead<T>(load: (signal: AbortSignal) => Promise<T>, verify: LinkProps['verify'], enabled = true, interval = 0) {
  const [result, setResult] = useState<{ load: typeof load; value?: T; failure?: Message }>()
  useEffect(() => {
    if (!enabled) return
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined
    let pending = false
    const refresh = async () => {
      if (pending || controller.signal.aborted || (interval && document.hidden)) return
      clearTimeout(timer)
      pending = true
      try {
        const value = await load(controller.signal)
        if (!controller.signal.aborted) setResult({ load, value })
      } catch (error) {
        if (controller.signal.aborted) return
        const denied = error instanceof IdentityError && ['unauthenticated', 'invalid'].includes(error.kind)
        setResult({ load, failure: denied ? 'linkReadDenied' : 'linkReadFailed' })
        if (denied) void verify()
      } finally {
        pending = false
        if (interval && !controller.signal.aborted && !document.hidden) timer = setTimeout(() => { void refresh() }, interval)
      }
    }
    const resume = () => {
      clearTimeout(timer)
      if (!document.hidden) void refresh()
    }
    void refresh()
    if (interval) document.addEventListener('visibilitychange', resume)
    return () => {
      controller.abort()
      clearTimeout(timer)
      if (interval) document.removeEventListener('visibilitychange', resume)
    }
  }, [load, verify, enabled, interval])
  return result?.load === load ? result : undefined
}

export function LinkTime({ value }: { value: string }) {
  const { i18n } = useTranslation()
  return <time dateTime={value}>{new Intl.DateTimeFormat(i18n.language, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))}</time>
}
