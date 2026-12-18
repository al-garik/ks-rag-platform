import { useLayoutEffect, useRef, useState, type FormEvent } from 'react'
import { Button, PasswordInput, Radio, TextInput } from '@mantine/core'
import { useBeforeUnload, useBlocker } from 'react-router'
import { useTranslation } from 'react-i18next'
import { useSecretForm } from '../identity/AccountEntry'
import { useAttempt } from '../identity/Entry'
import type { Pool, PoolChange } from '../identity/api'
import { fieldSize, passwordClasses, textClasses } from '../shared/controls'
import type { Message } from '../shared/locale'
import { WorkbenchDialog } from '../shared/overlays'
import { Callout } from '../shared/ui'

const invalidText = /[\p{Cc}\p{Cs}\p{Zl}\p{Zp}\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]/u
const length = (value: string) => Array.from(value).length
function validText(value: string, maximum: number) {
  return !invalidText.test(value) && length(value) <= maximum && length(value.trim().normalize('NFC')) <= maximum
}

export function PoolDialog({ pool, fresh, change, reauthenticate, close, complete }: {
  pool?: Pool; fresh: boolean; change: (change: PoolChange) => Promise<void>; reauthenticate: (password: string) => Promise<void>
  close: (reload: boolean) => void; complete: () => void
}) {
  const { t } = useTranslation()
  const [values, setValues] = useState({ name: pool?.name ?? '', description: pool?.description ?? '', cap: String(pool?.concurrency_cap ?? ''), enabled: pool?.enabled ?? false })
  const [errors, setErrors] = useState<Partial<Record<'name' | 'description' | 'cap', Message>>>({})
  const [forcedPassword, setForcedPassword] = useState(false)
  const [terminal, setTerminal] = useState<Message>()
  const [discard, setDiscard] = useState(false)
  const attempt = useAttempt()
  const form = useSecretForm()
  const submitButton = useRef<HTMLButtonElement>(null)
  const alive = useRef(false)
  const dirty = values.name !== (pool?.name ?? '') || values.description !== (pool?.description ?? '')
    || values.cap !== String(pool?.concurrency_cap ?? '') || values.enabled !== (pool?.enabled ?? false)
  const needsPassword = forcedPassword || !fresh
  const blocked = useBlocker(({ currentLocation, nextLocation }) => (dirty || attempt.busy) && currentLocation.pathname !== nextLocation.pathname)
  const leaving = blocked.state === 'blocked'
  const decided = leaving || discard
  useBeforeUnload((event) => { if (dirty || attempt.busy) { event.preventDefault(); event.returnValue = '' } })
  useLayoutEffect(() => { alive.current = true; return () => { alive.current = false } }, [])
  const finish = useRef(complete)
  useLayoutEffect(() => {
    finish.current = () => { if (blocked.state === 'blocked') blocked.reset(); complete() }
  }, [blocked, complete])
  const hadPassword = useRef(needsPassword)
  useLayoutEffect(() => {
    if (attempt.busy) return
    if (hadPassword.current && !needsPassword) submitButton.current?.focus()
    else if (!hadPassword.current && needsPassword) form.current?.querySelector<HTMLInputElement>('[name=password]')?.focus()
    hadPassword.current = needsPassword
  }, [attempt.busy, needsPassword, form])

  function cancel() {
    if (attempt.busy) return
    if (leaving) blocked.reset()
    else if (discard) setDiscard(false)
    else if (dirty && !terminal) setDiscard(true)
    else close(!!terminal)
  }
  function update(key: 'name' | 'description' | 'cap', value: string) {
    setValues((previous) => ({ ...previous, [key]: value }))
    setErrors((previous) => ({ ...previous, [key]: undefined }))
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (decided || terminal || (pool && !dirty)) return
    const cap = Number(values.cap)
    const invalid: typeof errors = {}
    if (!values.name.trim() || !validText(values.name, 128)) invalid.name = 'invalidPoolName'
    if (!validText(values.description, 512)) invalid.description = 'invalidPoolDescription'
    if (!/^[0-9]+$/.test(values.cap) || cap < 1 || cap > 2147483647) invalid.cap = 'invalidPoolCap'
    setErrors(invalid)
    if (Object.keys(invalid).length) {
      event.currentTarget.querySelector<HTMLInputElement>(`[name=${Object.keys(invalid)[0]}]`)?.focus()
      return
    }
    const password = event.currentTarget.querySelector<HTMLInputElement>('[name=password]')
    await attempt.run(async () => {
      if (needsPassword) {
        if (!password) return
        const value = password.value
        password.value = ''
        await reauthenticate(value)
        if (alive.current) setForcedPassword(false)
      } else {
        await change({ pool, name: values.name, description: values.description, concurrency_cap: cap, enabled: values.enabled })
        if (alive.current) finish.current()
      }
    }, (error) => {
      if (!alive.current) return
      if (error.kind === 'freshness') setForcedPassword(true)
      else if (error.kind === 'credentials') { attempt.setFailure({ key: 'currentPasswordRejected' }); password?.focus() }
      else if (error.kind === 'invalid' || needsPassword && error.kind === 'unavailable') {
        attempt.setFailure({ key: error.kind === 'invalid' ? 'invalidRequest' : 'requestUnavailable' })
      } else setTerminal(error.kind === 'pool-changed' ? 'poolChanged' : error.kind === 'missing' ? 'poolMissing'
        : error.kind === 'denied' || error.kind === 'unauthenticated' ? 'poolDenied' : 'poolUnconfirmed')
    })
  }
  const locked = attempt.busy || decided || !!terminal
  return <WorkbenchDialog opened title={t(pool ? 'editPool' : 'createPool')} onClose={cancel} busy={attempt.busy} returnFocus={false}>
    <form method="post" ref={form} className="pools-form" aria-busy={attempt.busy} onSubmit={(event) => { void submit(event) }} noValidate>
      {pool && <p className="pool-reference">{t('poolId')}: <code>{pool.id}</code></p>}
      <TextInput name="name" label={t('poolName')} required value={values.name} onChange={(event) => update('name', event.currentTarget.value)}
        size={fieldSize} classNames={textClasses} error={errors.name && t(errors.name)} readOnly={locked} data-autofocus />
      <TextInput name="description" label={t('poolDescription')} value={values.description} onChange={(event) => update('description', event.currentTarget.value)}
        size={fieldSize} classNames={textClasses} error={errors.description && t(errors.description)} readOnly={locked} />
      <TextInput name="cap" label={t('poolCap')} description={t('poolCapHelp')} inputMode="numeric" required value={values.cap}
        onChange={(event) => update('cap', event.currentTarget.value)} size={fieldSize} classNames={textClasses} error={errors.cap && t(errors.cap)} readOnly={locked} />
      <Radio.Group label={t('poolState')} description={t('poolStateHelp')} classNames={{ label: 'field-label', description: 'field-description' }}
        value={values.enabled ? 'enabled' : 'disabled'}
        onChange={(value) => setValues((previous) => ({ ...previous, enabled: value === 'enabled' }))}>
        <div className="pools-state-options">
          <Radio value="disabled" label={t('poolDisabled')} disabled={locked} />
          <Radio value="enabled" label={t('poolEnabled')} disabled={locked} />
        </div>
      </Radio.Group>
      {needsPassword && !terminal && <PasswordInput name="password" label={t('currentPassword')} description={t('adminFreshPasswordHelp')}
        size={fieldSize} classNames={passwordClasses} required readOnly={locked} autoComplete="current-password"
        visibilityToggleFocusable visibilityToggleButtonProps={{ 'aria-label': t('toggleCurrentPassword') }} />}
      {terminal && <Callout>{t(terminal)}</Callout>}
      {attempt.failure && <Callout>{t(attempt.failure.key, { seconds: attempt.failure.seconds })}</Callout>}
      {decided && <Callout kind="notice">{t(attempt.busy ? 'waitForSave' : 'discardPoolDraft')}</Callout>}
      <div className="form-actions">
        <Button className="button secondary" type="button" disabled={attempt.busy} onClick={cancel}>
          {t(decided ? 'stay' : terminal ? 'closeRefreshPool' : 'cancel')}
        </Button>
        {decided ? <Button className="button secondary" type="button" disabled={attempt.busy} onClick={() => {
          if (blocked.state === 'blocked') blocked.proceed()
          close(!!terminal)
        }}>{t('discard')}</Button> : !terminal && <Button className="button primary" ref={submitButton} type="submit"
          disabled={attempt.busy || attempt.backoff || !!pool && !dirty}>
          {t(attempt.busy ? 'adminSubmitting' : needsPassword ? 'confirmPasswordAction' : pool ? 'savePool' : 'createPool')}
        </Button>}
      </div>
    </form>
  </WorkbenchDialog>
}
