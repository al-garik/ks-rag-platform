import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent } from 'react'
import { Button, PasswordInput, TextInput } from '@mantine/core'
import { Link } from 'react-router'
import { useTranslation } from 'react-i18next'
import { identity, IdentityError, newOperationId, validLogin, type Credentials } from './api'
import { clearProof, clearReceipt, readProof, readReceipt, saveReceipt, subscribeProof, validProof } from './bootstrap'
import { Callout, Heading, NavButton } from '../shared/ui'
import type { Message } from '../shared/locale'
import type { Notice } from './session'

export function useAttempt() {
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState<{ key: Message; seconds?: number }>()
  const [backoff, setBackoff] = useState(false)
  const timer = useRef<number | undefined>(undefined)
  const inFlight = useRef(false)
  useEffect(() => () => window.clearTimeout(timer.current), [])
  function hold(seconds: number) {
    setBackoff(true)
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setBackoff(false), seconds * 1000)
  }
  async function run(work: () => Promise<void>, onError: (error: IdentityError) => void) {
    if (inFlight.current || backoff) return
    inFlight.current = true
    setFailure(undefined)
    setBusy(true)
    try { await work() } catch (error) {
      const safe = error instanceof IdentityError ? error : new IdentityError('unavailable')
      if (safe.kind === 'throttled') {
        const seconds = safe.retrySeconds ?? 1
        hold(seconds)
        setFailure({ key: 'throttled', seconds })
      } else onError(safe)
    } finally {
      inFlight.current = false
      setBusy(false)
    }
  }
  return { busy, backoff, failure, setFailure, run }
}

export const textClasses = { input: 'field-input', label: 'field-label', required: 'field-required', description: 'field-description', error: 'field-error' }
export const passwordClasses = { ...textClasses, innerInput: 'password-inner', visibilityToggle: 'visibility-toggle' }

export function SignIn({ signIn, notice }: { signIn: (value: Credentials) => Promise<void>; notice?: Notice }) {
  const { t } = useTranslation()
  const attempt = useAttempt()
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    await attempt.run(async () => {
      const password = form.elements.namedItem('password') as HTMLInputElement
      await signIn({ login: String(data.get('username')), password: password.value })
    }, (error) => {
      attempt.setFailure({ key: error.kind === 'credentials' ? 'credentialsRejected' : error.kind === 'invalid' ? 'invalidRequest' : 'requestUnavailable' })
    })
  }
  return <>
    <header className="task-heading"><Heading focus>{t('signIn')}</Heading><p>{t('signInIntro')}</p></header>
    {notice && <Callout kind={notice === 'sessionNotEstablished' || notice === 'passwordChangeUnconfirmed' ? 'error' : 'notice'}>{t(notice)}</Callout>}
    <form method="post" className="entry-form" aria-busy={attempt.busy} onSubmit={(event) => { void submit(event) }}>
      <TextInput classNames={textClasses} label={t('username')} name="username" autoComplete="username" autoCapitalize="none" spellCheck={false} required readOnly={attempt.busy} />
      <PasswordInput classNames={passwordClasses} label={t('password')} name="password" autoComplete="current-password" required readOnly={attempt.busy}
        visibilityToggleFocusable visibilityToggleButtonProps={{ 'aria-label': t('togglePassword') }} />
      {attempt.failure && <Callout>{t(attempt.failure.key, { seconds: attempt.failure.seconds })}</Callout>}
      <Button className="button primary" type="submit" disabled={attempt.busy || attempt.backoff}>
        {t(attempt.busy ? 'signingIn' : 'signIn')}
      </Button>
    </form>
    <div className="entry-note"><Link to="/recover">{t('forgotPassword')}</Link><p>{t('signInHelp')}</p></div>
  </>
}

export function SetupForm() {
  const { t } = useTranslation()
  const attempt = useAttempt()
  const linkProof = useSyncExternalStore(subscribeProof, readProof)
  const [complete, setComplete] = useState(false)
  const [uncertain, setUncertain] = useState(readReceipt)
  const [errors, setErrors] = useState<Record<string, Message>>({})
  const resume = useRef<string | undefined>(undefined)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    const login = String(data.get('username'))
    const password = String(data.get('password'))
    const proof = readProof() ?? String(data.get('proof'))
    const normalized = password.normalize('NFC')
    const length = Array.from(normalized).length
    const next: Record<string, Message> = {}
    if (!validProof(proof)) next.proof = 'proofInvalid'
    if (!validLogin(login)) next.username = 'usernameInvalid'
    if (length < 15 || length > 128 || new TextEncoder().encode(password).length > 1024) next.password = 'passwordInvalid'
    if (normalized !== String(data.get('confirm')).normalize('NFC')) next.confirm = 'passwordsDiffer'
    setErrors(next)
    attempt.setFailure(undefined)
    const first = Object.keys(next)[0]
    if (first) {
      ;(form.elements.namedItem(first) as HTMLInputElement | null)?.focus()
      return
    }
    await attempt.run(async () => {
      const operation = resume.current ?? newOperationId()
      try {
        saveReceipt(operation)
      } catch {
        attempt.setFailure({ key: 'receiptUnavailable' })
        return
      }
      try {
        await identity.setup({ login, password, proof, operation_id: operation })
        clearReceipt()
        clearProof()
        setComplete(true)
      } catch (error) {
        if (!(error instanceof IdentityError) || error.kind === 'unavailable') {
          clearProof()
          setUncertain(operation)
        } else {
          clearReceipt()
          if (error.kind !== 'throttled') resume.current = undefined
          throw error
        }
      }
    }, () => {
      attempt.setFailure({ key: 'setupRejected' })
      clearProof()
    })
  }
  if (complete) return <div className="entry-result">
    <Heading focus>{t('setupDone')}</Heading><p>{t('setupNext')}</p><NavButton to="/sign-in">{t('signIn')}</NavButton>
  </div>
  if (uncertain) return <div className="entry-result">
    <Heading focus>{t('setup')}</Heading><Callout>{t('setupUnconfirmed')}</Callout>
    <div>{t('operation')}<code className="receipt">{uncertain}</code></div>
    <Button className="button secondary" onClick={() => {
      resume.current = uncertain
      setUncertain(undefined)
    }}>{t('resumeSetup')}</Button>
    <Link to="/sign-in">{t('returnToSignIn')}</Link>
  </div>
  const error = (field: string) => errors[field] ? t(errors[field]) : undefined
  return <>
    <header className="task-heading"><Heading focus>{t('setup')}</Heading><p>{t('setupIntro')}</p></header>
    <form method="post" className="entry-form" aria-busy={attempt.busy} onSubmit={(event) => { void submit(event) }}>
      {linkProof ? <Callout kind="notice">{t('proofReceived')}</Callout> :
        <TextInput classNames={textClasses} type="password" autoComplete="off" label={t('proof')} name="proof" description={t('proofHelp')} error={error('proof')} required readOnly={attempt.busy} />}
      <TextInput classNames={textClasses} label={t('username')} description={t('usernameHelp')} error={error('username')}
        name="username" autoComplete="username" autoCapitalize="none" spellCheck={false} required readOnly={attempt.busy} />
      <PasswordInput classNames={passwordClasses} label={t('password')} description={t('passwordHelp')} error={error('password')}
        name="password" autoComplete="new-password" required readOnly={attempt.busy} visibilityToggleFocusable visibilityToggleButtonProps={{ 'aria-label': t('togglePassword') }} />
      <PasswordInput classNames={passwordClasses} label={t('confirmPassword')} error={error('confirm')} name="confirm" autoComplete="new-password"
        required readOnly={attempt.busy} visibilityToggleFocusable visibilityToggleButtonProps={{ 'aria-label': t('toggleConfirm') }} />
      {attempt.failure && <Callout>{t(attempt.failure.key, { seconds: attempt.failure.seconds })}</Callout>}
      <Button className="button primary" type="submit" disabled={attempt.busy || attempt.backoff}>{t(attempt.busy ? 'creating' : 'createAdmin')}</Button>
    </form>
    <div className="entry-note"><p>{t('setupOnce')}</p><Link to="/sign-in">{t('returnToSignIn')}</Link></div>
  </>
}
