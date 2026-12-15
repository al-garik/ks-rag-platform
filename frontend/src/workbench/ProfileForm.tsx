import { useState, type FormEvent } from 'react'
import { Button, Modal, TextInput } from '@mantine/core'
import { useBeforeUnload, useBlocker } from 'react-router'
import { useTranslation } from 'react-i18next'
import { avatarColors, avatarIcons, type Account, type Profile } from '../identity/api'
import { textClasses, useAttempt } from '../identity/Entry'
import { Callout } from '../shared/ui'
import { Avatar } from './Avatar'

const equal = (a: Profile, b: Profile) => a.display_name === b.display_name && a.contact_email === b.contact_email
  && a.avatar_icon === b.avatar_icon && a.avatar_color === b.avatar_color

export function ProfileForm({ account, save }: { account: Account; save: (profile: Profile) => Promise<void> }) {
  const { t } = useTranslation()
  const [draft, setDraft] = useState<Profile>()
  const value = draft ?? account.profile
  const dirty = !equal(value, account.profile)
  const [saved, setSaved] = useState(false)
  const [invalid, setInvalid] = useState<'display_name' | 'contact_email' | 'avatar'>()
  const attempt = useAttempt()
  const blocker = useBlocker(({ currentLocation, nextLocation }) => (dirty || attempt.busy)
    && currentLocation.pathname !== nextLocation.pathname)
  useBeforeUnload((event) => { if (dirty || attempt.busy) event.preventDefault() })

  function edit(changes: Partial<Profile>) {
    const next = { ...value, ...changes }
    setDraft(equal(next, account.profile) ? undefined : next)
    setSaved(false)
    setInvalid(undefined)
    attempt.setFailure(undefined)
  }
  function discard() {
    setDraft(undefined)
    setSaved(false)
    setInvalid(undefined)
    attempt.setFailure(undefined)
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!dirty) return
    const form = event.currentTarget
    setInvalid(undefined)
    setSaved(false)
    await attempt.run(async () => {
      await save(value)
      setDraft(undefined)
      setSaved(true)
    }, (error) => {
      if (error.kind === 'invalid-profile-display_name' || error.kind === 'invalid-profile-contact_email' || error.kind === 'invalid-profile-avatar') {
        const field = error.kind === 'invalid-profile-display_name' ? 'display_name' : error.kind === 'invalid-profile-contact_email' ? 'contact_email' : 'avatar'
        setInvalid(field)
        if (field !== 'avatar') (form.elements.namedItem(field) as HTMLInputElement | null)?.focus()
      } else attempt.setFailure({ key: error.kind === 'invalid' ? 'invalidRequest' : 'requestUnavailable' })
    })
  }

  return <section className="task-section" aria-labelledby="profile-title">
    <h2 id="profile-title">{t('profile')}</h2>
    <form method="post" className="profile-form" onSubmit={(event) => { void submit(event) }} aria-busy={attempt.busy}>
      <TextInput classNames={textClasses} label={t('displayName')} description={t('displayNameHelp')} name="display_name"
        autoComplete="off" dir="auto" value={value.display_name} readOnly={attempt.busy}
        error={invalid === 'display_name' && t('invalidDisplayName')} onChange={(event) => edit({ display_name: event.currentTarget.value })} />
      <TextInput classNames={textClasses} label={t('contactEmail')} description={t('contactEmailHelp')} name="contact_email" type="email"
        autoComplete="off" value={value.contact_email ?? ''} readOnly={attempt.busy} maxLength={254}
        error={invalid === 'contact_email' && t('invalidContactEmail')} onChange={(event) => edit({ contact_email: event.currentTarget.value || null })} />
      <div className="avatar-settings">
        <div className="avatar-preview"><Avatar account={{ login: account.login, profile: value }} /><span>{t('avatarPreview')}</span></div>
        <div className="avatar-inputs">
          <label>{t('avatarStyle')}<select className="select" value={value.avatar_icon} disabled={attempt.busy}
            onChange={(event) => edit({ avatar_icon: event.currentTarget.value as Profile['avatar_icon'] })}>
            {avatarIcons.map((icon) => <option key={icon} value={icon}>{t(`avatar_${icon}`)}</option>)}
          </select></label>
          <label>{t('avatarColor')}<select className="select" value={value.avatar_color} disabled={attempt.busy}
            onChange={(event) => edit({ avatar_color: event.currentTarget.value as Profile['avatar_color'] })}>
            {avatarColors.map((color) => <option key={color} value={color}>{t(`avatar_${color}`)}</option>)}
          </select></label>
        </div>
      </div>
      {invalid === 'avatar' && <Callout>{t('invalidAvatar')}</Callout>}
      {attempt.failure && <Callout>{t(attempt.failure.key, { seconds: attempt.failure.seconds })}</Callout>}
      {saved && <Callout kind="notice">{t('profileSaved')}</Callout>}
      <div className="form-actions">
        <Button className="button primary" type="submit" disabled={!dirty || attempt.busy || attempt.backoff}>{t(attempt.busy ? 'saving' : 'saveProfile')}</Button>
        <Button className="button secondary" type="button" disabled={!dirty || attempt.busy} onClick={discard}>{t('discard')}</Button>
      </div>
    </form>
    <Modal closeButtonProps={{ 'aria-label': t('closeDialog') }} opened={blocker.state === 'blocked'} onClose={() => blocker.reset?.()} title={t('unsavedProfile')} centered classNames={{ content: 'task-dialog' }}>
      <p>{t(attempt.busy ? 'waitForSave' : 'unsavedProfileHelp')}</p>
      <div className="form-actions">
        <Button className="button primary" data-autofocus onClick={() => blocker.reset?.()}>{t('stay')}</Button>
        <Button className="button secondary" disabled={attempt.busy} onClick={() => blocker.proceed?.()}>{t(dirty ? 'discardLeave' : 'continue')}</Button>
      </div>
    </Modal>
  </section>
}
