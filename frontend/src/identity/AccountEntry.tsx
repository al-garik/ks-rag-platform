import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent } from 'react'
import { Button, PasswordInput, TextInput } from '@mantine/core'
import { Link } from 'react-router'
import { useTranslation } from 'react-i18next'
import { Callout, Heading, NavButton, TaskHeading } from '../shared/ui'
import type { Message } from '../shared/locale'
import { identity, IdentityError, validLogin, type PasswordChange } from './api'
import { clearProof, readProof, subscribeProof, validProof } from './bootstrap'
import { fieldSize, passwordClasses, textClasses } from '../shared/controls'
import { useAttempt } from './Entry'

export function useSecretForm() {
  const form = useRef<HTMLFormElement>(null)
  useEffect(() => {
    const reset = () => form.current?.reset()
    window.addEventListener('pagehide', reset)
    return () => window.removeEventListener('pagehide', reset)
  }, [])
  return form
}

function checkNewPassword(data: FormData, errors: Record<string, Message>) {
  const password = String(data.get('password'))
  const normalized = password.normalize('NFC')
  const length = Array.from(normalized).length
  if (length < 15 || length > 128 || new TextEncoder().encode(password).length > 1024) errors.password = 'passwordInvalid'
  if (normalized !== String(data.get('confirm')).normalize('NFC')) errors.confirm = 'passwordsDiffer'
  return password
}

function focusField(form: HTMLFormElement, name: string) {
  ;(form.elements.namedItem(name) as HTMLInputElement | null)?.focus()
}

function clearFields(form: HTMLFormElement, ...names: string[]) {
  for (const name of names) {
    const field = form.elements.namedItem(name)
    if (field instanceof HTMLInputElement) field.value = ''
  }
}

function NewPasswordFields({ errors, busy }: { errors: Record<string, Message>; busy: boolean }) {
  const { t } = useTranslation()
  return <>
    <PasswordInput size={fieldSize} classNames={passwordClasses} label={t('newPassword')} name="password" autoComplete="new-password" required
      description={t('passwordHelp')} error={errors.password && t(errors.password)} readOnly={busy}
      visibilityToggleFocusable visibilityToggleButtonProps={{ 'aria-label': t('toggleNewPassword') }} />
    <PasswordInput size={fieldSize} classNames={passwordClasses} label={t('confirmPassword')} name="confirm" autoComplete="new-password" required
      error={errors.confirm && t(errors.confirm)} readOnly={busy}
      visibilityToggleFocusable visibilityToggleButtonProps={{ 'aria-label': t('toggleConfirm') }} />
  </>
}

export function RedeemForm({ action }: { action: 'register' | 'recover' }) {
  const { t } = useTranslation()
  const attempt = useAttempt()
  const form = useSecretForm()
  const path = action === 'register' ? '/register' : '/recover'
  const linkProof = useSyncExternalStore(subscribeProof, () => readProof(path))
  const invite = action === 'register'
  const [result, setResult] = useState<'confirmed' | 'unconfirmed'>()
  const [errors, setErrors] = useState<Record<string, Message>>({})

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const element = event.currentTarget
    const data = new FormData(element)
    const login = String(data.get('username'))
    const proof = readProof(path) ?? String(data.get('proof'))
    const next: Record<string, Message> = {}
    if (!validProof(proof)) next.proof = 'entryProofInvalid'
    if (!validLogin(login)) next.username = 'usernameInvalid'
    const password = checkNewPassword(data, next)
    setErrors(next)
    attempt.setFailure(undefined)
    const first = Object.keys(next)[0]
    if (first) return focusField(element, first)
    await attempt.run(async () => {
      try {
        await identity.redeem(action, { login, password, proof })
        clearProof()
        setResult('confirmed')
      } catch (error) {
        if (error instanceof IdentityError && error.kind !== 'unavailable') throw error
        clearProof()
        setResult('unconfirmed')
      } finally {
        clearFields(element, 'password', 'confirm')
      }
    }, () => attempt.setFailure({ key: invite ? 'invitationRejected' : 'recoveryRejected' }))
  }
  if (result) return <div className="entry-result">
    <Heading focus>{t(result === 'unconfirmed' ? 'entryUnconfirmed' : invite ? 'registrationDone' : 'recoveryDone')}</Heading>
    {result === 'unconfirmed' ? <Callout>{t('entryUnconfirmedHelp')}</Callout> : <p>{t('setupNext')}</p>}
    <NavButton to="/sign-in">{t('signIn')}</NavButton>
  </div>
  return <>
    <TaskHeading title={t(invite ? 'registration' : 'recovery')} description={t(invite ? 'registrationIntro' : 'recoveryIntro')} />
    <form ref={form} method="post" className="entry-form" aria-busy={attempt.busy} onSubmit={(event) => { void submit(event) }}>
      {linkProof ? <Callout kind="notice">{t('entryProofReceived')}</Callout> :
        <TextInput size={fieldSize} classNames={textClasses} type="password" autoComplete="off" label={t('entryProof')} name="proof"
          description={t('entryProofHelp')} error={errors.proof && t(errors.proof)} required readOnly={attempt.busy} />}
      <TextInput size={fieldSize} classNames={textClasses} label={t('username')} name="username" autoComplete="username" autoCapitalize="none" spellCheck={false}
        description={t(invite ? 'invitationUsernameHelp' : 'recoveryUsernameHelp')} error={errors.username && t(errors.username)} required readOnly={attempt.busy} />
      <NewPasswordFields errors={errors} busy={attempt.busy} />
      {attempt.failure && <Callout>{t(attempt.failure.key, { seconds: attempt.failure.seconds })}</Callout>}
      <Button className="button primary" type="submit" disabled={attempt.busy || attempt.backoff}>
        {t(attempt.busy ? 'submittingPassword' : invite ? 'register' : 'resetPassword')}
      </Button>
    </form>
    <div className="entry-note"><Link to="/sign-in">{t('returnToSignIn')}</Link></div>
  </>
}

export function ChangePasswordForm({ changePassword }: { changePassword: (body: PasswordChange) => Promise<void> }) {
  const { t } = useTranslation()
  const attempt = useAttempt()
  const form = useSecretForm()
  const [errors, setErrors] = useState<Record<string, Message>>({})
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const element = event.currentTarget
    const data = new FormData(element)
    const next: Record<string, Message> = {}
    const password = checkNewPassword(data, next)
    setErrors(next)
    attempt.setFailure(undefined)
    const first = Object.keys(next)[0]
    if (first) return focusField(element, first)
    await attempt.run(async () => {
      try {
        await changePassword({ current_password: String(data.get('current')), new_password: password })
      } finally {
        clearFields(element, 'current', 'password', 'confirm')
      }
    }, (error) => {
      if (error.kind === 'incorrect-current-password') {
        setErrors({ current: 'currentPasswordRejected' })
        focusField(element, 'current')
      } else {
        attempt.setFailure({ key: error.kind === 'unavailable' ? 'passwordChangeUnconfirmed' : 'invalidRequest' })
      }
    })
  }
  return <>
    <TaskHeading title={t('security')} description={t('changePasswordIntro')} />
    <form ref={form} method="post" className="settings-form security-form" aria-labelledby="change-password-title" aria-busy={attempt.busy} onSubmit={(event) => { void submit(event) }}>
      <h2 id="change-password-title">{t('changePassword')}</h2>
      <PasswordInput size={fieldSize} classNames={passwordClasses} label={t('currentPassword')} name="current" autoComplete="current-password" required
        error={errors.current && t(errors.current)} readOnly={attempt.busy} visibilityToggleFocusable
        visibilityToggleButtonProps={{ 'aria-label': t('toggleCurrentPassword') }} />
      <NewPasswordFields errors={errors} busy={attempt.busy} />
      {attempt.failure && <Callout>{t(attempt.failure.key, { seconds: attempt.failure.seconds })}</Callout>}
      <div className="form-actions">
        <Button className="button primary" type="submit" disabled={attempt.busy || attempt.backoff}>
          {t(attempt.busy ? 'submittingPassword' : 'changePassword')}
        </Button>
        <Button component={Link} to="/account" className="button secondary">{t('cancel')}</Button>
      </div>
    </form>
  </>
}
