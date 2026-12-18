import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { IdentityError, type LinkChange, type LinkReceipt, type Snapshot } from '../identity/api'
import type { Message } from '../shared/locale'

export type LinkProps = { snapshot: Snapshot; verify: () => Promise<void>; reauthenticate: (password: string) => Promise<void>;
  change: (command: LinkChange) => Promise<LinkReceipt | undefined> }

export function useLinkRead<T>(load: (signal: AbortSignal) => Promise<T>, verify: LinkProps['verify'], enabled = true) {
  const [result, setResult] = useState<{ load: typeof load; value?: T; failure?: Message }>()
  useEffect(() => {
    if (!enabled) return
    const controller = new AbortController()
    void load(controller.signal).then((value) => {
      if (!controller.signal.aborted) setResult({ load, value })
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return
      const denied = error instanceof IdentityError && ['unauthenticated', 'invalid'].includes(error.kind)
      setResult({ load, failure: denied ? 'linkReadDenied' : 'linkReadFailed' })
      if (denied) void verify()
    })
    return () => controller.abort()
  }, [load, verify, enabled])
  return result?.load === load ? result : undefined
}

export function LinkTime({ value }: { value: string }) {
  const { i18n } = useTranslation()
  return <time dateTime={value}>{new Intl.DateTimeFormat(i18n.language, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))}</time>
}
