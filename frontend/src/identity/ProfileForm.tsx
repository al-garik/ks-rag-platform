import { useLayoutEffect, useRef, useState, type FormEvent } from 'react'
import { Button, TextInput } from '@mantine/core'
import { useBeforeUnload, useBlocker } from 'react-router'
import { useTranslation } from 'react-i18next'
import { avatarColors, avatarIcons, type Account, type Profile } from './api'
import { useAttempt } from './Entry'
import { fieldSize, textClasses, WorkbenchSelect } from '../shared/controls'
import { Help, useFeedback, WorkbenchDialog } from '../shared/overlays'
import { Callout } from '../shared/ui'
import { Avatar } from '../workbench/Avatar'

const equal = (a: Profile, b: Profile) => a.display_name === b.display_name && a.contact_email === b.contact_email
  && a.avatar_icon === b.avatar_icon && a.avatar_color === b.avatar_color

export function ProfileForm({ account, save, signOut, registerSignOutGuard }: {
  account: Account; save: (profile: Profile) => Promise<void>; signOut: () => Promise<void>;
  registerSignOutGuard: (guard: () => void) => () => void
}) {
  const { t } = useTranslation()
  const [draft, setDraft] = useState<Profile>()
  const value = draft ?? account.profile
  const dirty = !equal(value, account.profile)
  const form = useRef<HTMLFormElement>(null)
  const leaveAfterSave = useRef<(() => void) | undefined>(undefined)
  const [settled, setSettled] = useState<{ committed: boolean; destination?: () => void }>()
  const [signOutRequested, setSignOutRequested] = useState(false)
  const toast = useFeedback()
  const [invalid, setInvalid] = useState<'display_name' | 'contact_email' | 'avatar'>()
  const attempt = useAttempt()
  const blockedFrom = useRef<HTMLElement | null>(null)
  const blocker = useBlocker(({ currentLocation, nextLocation }) => {
    if ((!dirty && !attempt.busy) || currentLocation.pathname === nextLocation.pathname) return false
    const active = document.activeElement
    if (active instanceof HTMLElement && !active.closest('[role=dialog]')) blockedFrom.current = active
    return true
  })
  useBeforeUnload((event) => { if (dirty || attempt.busy) event.preventDefault() })

  const signingOut = signOutRequested && blocker.state !== 'blocked'
  const destination = blocker.proceed ?? (signingOut ? signOut : undefined)
  useLayoutEffect(() => {
    if (dirty) return registerSignOutGuard(() => setSignOutRequested(true))
  }, [dirty, registerSignOutGuard])

  // React Router may replace a blocked navigation, for instance on another Back action.
  // Match the exact blocker in committed state, never call a captured callback on settlement.
  useLayoutEffect(() => {
    if (blocker.state === 'blocked' && signOutRequested) setSignOutRequested(false)
    if (destination !== leaveAfterSave.current) leaveAfterSave.current = undefined
    if (!settled) return
    const proceed = settled.destination && settled.destination === leaveAfterSave.current
    leaveAfterSave.current = undefined
    setSettled(undefined)
    if (settled.committed) toast('profileSaved')
    if (proceed) {
      setSignOutRequested(false)
      if (settled.committed) void destination?.()
      else blocker.reset?.()
    }
  }, [blocker, destination, settled, signOutRequested, toast])

  function edit(changes: Partial<Profile>) {
    const next = { ...value, ...changes }
    setDraft(equal(next, account.profile) ? undefined : next)
    setInvalid(undefined)
    attempt.setFailure(undefined)
  }
  function discard() {
    setDraft(undefined)
    setInvalid(undefined)
    attempt.setFailure(undefined)
  }
  function stay() {
    leaveAfterSave.current = undefined
    setSignOutRequested(false)
    if (blocker.state === 'blocked') {
      const target = blockedFrom.current
      blockedFrom.current = null
      blocker.reset()
      requestAnimationFrame(() => {
        if (target?.isConnected && target.getClientRects().length) target.focus({ preventScroll: true })
      })
    }
  }
  function saveAndLeave() {
    const element = form.current
    if (!element || !destination || attempt.busy || attempt.backoff) return
    if (!element.checkValidity()) {
      stay()
      requestAnimationFrame(() => { if (element.isConnected) element.reportValidity() })
      return
    }
    leaveAfterSave.current = destination
    void persist(element, destination)
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void persist(event.currentTarget)
  }
  async function persist(element: HTMLFormElement, destination?: () => void) {
    if (!dirty) return
    setInvalid(undefined)
    let committed = false
    let rejectedField: 'display_name' | 'contact_email' | undefined
    const attempted = await attempt.run(async () => {
      await save(value)
      committed = true
      setDraft(undefined)
    }, (error) => {
      if (error.kind === 'invalid-profile-display_name' || error.kind === 'invalid-profile-contact_email' || error.kind === 'invalid-profile-avatar') {
        const field = error.kind === 'invalid-profile-display_name' ? 'display_name' : error.kind === 'invalid-profile-contact_email' ? 'contact_email' : 'avatar'
        setInvalid(field)
        if (field !== 'avatar') rejectedField = field
      } else attempt.setFailure({ key: error.kind === 'invalid' ? 'invalidRequest' : 'requestUnavailable' })
    })
    if (!attempted) return
    setSettled({ committed, destination })
    if (rejectedField) {
      const field = element.elements.namedItem(rejectedField) as HTMLInputElement | null
      requestAnimationFrame(() => { if (field?.isConnected) field.focus() })
    }
  }

  return <section className="settings-section" aria-labelledby="profile-title">
    <h2 id="profile-title">{t('profile')}</h2>
    <form ref={form} method="post" className="settings-form profile-form" onSubmit={(event) => { void submit(event) }} aria-busy={attempt.busy}>
      <TextInput size={fieldSize} classNames={textClasses} label={t('displayName')} description={t('displayNameHelp')} name="display_name"
        autoComplete="off" dir="auto" value={value.display_name} readOnly={attempt.busy}
        error={invalid === 'display_name' && t('invalidDisplayName')} onChange={(event) => edit({ display_name: event.currentTarget.value })} />
      <TextInput size={fieldSize} classNames={textClasses} label={t('contactEmail')} description={t('contactEmailHelp')} name="contact_email" type="email"
        autoComplete="off" value={value.contact_email ?? ''} readOnly={attempt.busy} maxLength={254}
        error={invalid === 'contact_email' && t('invalidContactEmail')} onChange={(event) => edit({ contact_email: event.currentTarget.value || null })} />
      <fieldset className="avatar-settings">
        <legend>{t('avatar')}</legend>
        <div className="avatar-controls">
          <div className="avatar-emblem">
            <div className="avatar-preview"><Avatar account={{ login: account.login, profile: value }} /><span className="sr-only">{t('avatarPreview')}</span></div>
            <Help label={t('avatarHelpTitle')}>{t('avatarHelp')}</Help>
          </div>
          <WorkbenchSelect label={t('avatarStyle')} value={value.avatar_icon} disabled={attempt.busy}
            data={avatarIcons.map((icon) => ({ value: icon, label: t(`avatar_${icon}`) }))}
            onChange={(selected) => { const icon = avatarIcons.find((option) => option === selected); if (icon) edit({ avatar_icon: icon }) }} />
          <WorkbenchSelect label={t('avatarColor')} value={value.avatar_color} disabled={attempt.busy}
            data={avatarColors.map((color) => ({ value: color, label: t(`avatar_${color}`) }))}
            onChange={(selected) => { const color = avatarColors.find((option) => option === selected); if (color) edit({ avatar_color: color }) }} />
        </div>
      </fieldset>
      {invalid === 'avatar' && <Callout>{t('invalidAvatar')}</Callout>}
      {attempt.failure && <Callout>{t(attempt.failure.key, { seconds: attempt.failure.seconds })}</Callout>}
      <div className="form-actions">
        <Button className="button primary" type="submit" loading={attempt.busy} disabled={!dirty || attempt.busy || attempt.backoff}>{t('saveProfile')}</Button>
        <Button className="button secondary" type="button" disabled={!dirty || attempt.busy} onClick={discard}>{t('discard')}</Button>
      </div>
    </form>
    <WorkbenchDialog opened={!!destination} onClose={stay} title={t('unsavedProfile')}>
      <p>{t(attempt.busy ? 'waitForSave' : dirty ? signingOut ? 'unsavedProfileSignOutHelp' : 'unsavedProfileHelp' : 'profileReadyToLeave')}</p>
      <div className="form-actions">
        <Button className="button secondary" data-autofocus onClick={stay}>{t('stay')}</Button>
        {dirty && <Button className="button primary" disabled={attempt.busy || attempt.backoff} onClick={saveAndLeave}>{t(signingOut ? 'saveAndSignOut' : 'saveAndLeave')}</Button>}
        <Button className="button secondary" disabled={attempt.busy} onClick={() => { void destination?.() }}>{t(signingOut ? 'discardSignOut' : dirty ? 'discardLeave' : 'continue')}</Button>
      </div>
    </WorkbenchDialog>
  </section>
}
