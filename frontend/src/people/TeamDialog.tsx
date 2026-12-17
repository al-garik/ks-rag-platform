import { useCallback, useLayoutEffect, useRef, useState, type FormEvent } from 'react'
import { Button, PasswordInput, Radio, TextInput } from '@mantine/core'
import { useBeforeUnload, useBlocker } from 'react-router'
import { useTranslation } from 'react-i18next'
import { identity, type Person, type Snapshot, type Team, type TeamChange } from '../identity/api'
import { useSecretForm } from '../identity/AccountEntry'
import { useAttempt } from '../identity/Entry'
import { fieldSize, passwordClasses, textClasses } from '../shared/controls'
import type { Message } from '../shared/locale'
import { WorkbenchDialog } from '../shared/overlays'
import { Callout } from '../shared/ui'
import { PersonLabel, TeamPaging, TeamReadState, TeamSearch, useTeamPages, useTeamRead } from './teams-read'

export type TeamIntent = ({ kind: 'create' } | { kind: 'rename' | 'enable' | 'disable' | 'add'; team: Team }
  | { kind: 'remove'; team: Team; person: Person }) & { source: HTMLElement }
export const teamCommandLabel: Record<TeamIntent['kind'], Message> = {
  create: 'createTeam', rename: 'renameTeam', disable: 'disableTeam', enable: 'enableTeam', add: 'addMember', remove: 'removeMember',
}
const invalidName = /[\p{Cc}\p{Cs}\p{Zl}\p{Zp}\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]/u

export function TeamDialog({ intent, snapshot, verify, reauthenticate, change, close, complete }: {
  intent: TeamIntent; snapshot: Snapshot; verify: () => Promise<void>; reauthenticate: (password: string) => Promise<void>
  change: (command: TeamChange) => Promise<string>; close: (refresh?: boolean) => void; complete: (id: string) => void
}) {
  const { t } = useTranslation()
  const { kind } = intent
  const title = teamCommandLabel[kind]
  const initial = intent.kind === 'rename' ? intent.team.name : ''
  const [name, setName] = useState(initial)
  const [person, setPerson] = useState<Person>()
  const [requirePassword, setRequirePassword] = useState(false)
  const [fieldError, setFieldError] = useState(false)
  const [terminal, setTerminal] = useState<Message>()
  const [discard, setDiscard] = useState(false)
  const attempt = useAttempt()
  const needsPassword = requirePassword || !snapshot.fresh
  const naming = kind === 'create' || kind === 'rename'
  const dirty = name !== initial || !!person
  const inputRef = useRef<HTMLInputElement>(null)
  const submitButton = useRef<HTMLButtonElement>(null)
  const wasPassword = useRef(needsPassword)
  useLayoutEffect(() => {
    if (wasPassword.current && !needsPassword && !attempt.busy) submitButton.current?.focus({ preventScroll: true })
    if (!attempt.busy) wasPassword.current = needsPassword
  }, [attempt.busy, needsPassword])
  const secretForm = useSecretForm()
  const alive = useRef(true)
  useLayoutEffect(() => { alive.current = true; return () => { alive.current = false } }, [])
  const blocker = useBlocker(({ currentLocation, nextLocation }) => (dirty || attempt.busy) && currentLocation.pathname !== nextLocation.pathname)
  useBeforeUnload(useCallback((event) => {
    if (dirty || attempt.busy) { event.preventDefault(); event.returnValue = '' }
  }, [dirty, attempt.busy]))
  const leaving = blocker.state === 'blocked'
  const pendingDecision = discard || leaving
  function requestClose() {
    if (attempt.busy) return
    if (leaving) blocker.reset()
    else if (discard) setDiscard(false)
    else if (dirty && !terminal) setDiscard(true)
    else close(!!terminal)
  }

  function buildChange(): TeamChange | undefined {
    if (intent.kind === 'create') return { kind: 'create', name }
    const base = { id: intent.team.id, version: intent.team.version }
    if (intent.kind === 'rename') return { ...base, kind: 'rename', name }
    if (intent.kind === 'add') return person && { ...base, kind: 'add', member: person.id }
    if (intent.kind === 'remove') return { ...base, kind: 'remove', member: intent.person.id }
    return { ...base, kind: intent.kind }
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pendingDecision || terminal) return
    const input = event.currentTarget.elements.namedItem('password') as HTMLInputElement | null
    if (naming && (!name.trim() || Array.from(name).length > 128 || invalidName.test(name))) {
      setFieldError(true)
      inputRef.current?.focus()
      return
    }
    if (naming && kind === 'rename' && name.trim().normalize('NFC') === initial) return
    const payload = buildChange()
    if (!payload) return
    await attempt.run(async () => {
      if (needsPassword && input) {
        const value = input.value
        input.value = ''
        await reauthenticate(value)
        if (alive.current) setRequirePassword(false)
        return
      }
      if (needsPassword) return
      const id = await change(payload)
      if (!alive.current) return
      // A Back pressed during a pending mutation leaves only after its result is known.
      // Do not race a confirmed result against a stale state from the request render.
      finish.current(id)
    }, (error) => {
      if (!alive.current) return
      if (error.kind === 'freshness') setRequirePassword(true)
      else if (error.kind === 'credentials') { attempt.setFailure({ key: 'currentPasswordRejected' }); input?.focus() }
      else if (error.kind === 'team-changed') setTerminal('teamChanged')
      else if (error.kind === 'member-ineligible') setTerminal('memberIneligible')
      else if (error.kind === 'missing') setTerminal('teamMissing')
      else if (error.kind === 'invalid' || error.kind === 'unauthenticated') setTerminal('teamRequestDenied')
      else if (needsPassword) attempt.setFailure({ key: 'requestUnavailable' })
      else setTerminal(kind === 'create' ? 'teamCreateUnconfirmed' : 'teamChangeUnconfirmed')
    })
  }
  const finish = useRef<(id: string) => void>(() => undefined)
  useLayoutEffect(() => {
    finish.current = (id) => { if (blocker.state === 'blocked') blocker.reset(); complete(id) }
  }, [blocker, complete])
  const disableForm = attempt.busy || pendingDecision || !!terminal
  const explanation = kind === 'disable' ? 'disableTeamHelp' : kind === 'enable' ? 'enableTeamHelp'
    : kind === 'remove' ? 'removeMemberHelp' : null
  return <WorkbenchDialog busy={attempt.busy} opened onClose={requestClose} returnFocus={false} title={t(title)}>
    <div className="teams-dialog">
      {'team' in intent && <p className="teams-target"><bdi>{intent.team.name}</bdi> <small>· {intent.team.id.slice(0, 8)}</small></p>}
      {intent.kind === 'remove' && <p className="teams-target"><PersonLabel person={intent.person} /></p>}
      {explanation && <p>{t(explanation)}</p>}
      {kind === 'add' && <CandidatePicker team={intent.team} snapshot={snapshot} verify={verify}
        value={person} select={setPerson} disabled={disableForm} onStale={setTerminal} />}
      <form method="post" ref={secretForm} className="teams-dialog-form" aria-busy={attempt.busy} onSubmit={(event) => { void submit(event) }}>
        {naming && <TextInput ref={inputRef} size={fieldSize} classNames={textClasses} name="name" label={t('teamName')}
          value={name} onChange={(event) => { setName(event.currentTarget.value); setFieldError(false) }}
          error={fieldError && t('invalidTeamName')} autoComplete="off" required readOnly={disableForm} data-autofocus />}
        {needsPassword && !terminal && <PasswordInput size={fieldSize} classNames={passwordClasses} name="password" label={t('currentPassword')}
          description={t('adminFreshPasswordHelp')} autoComplete="current-password" required readOnly={disableForm}
          visibilityToggleFocusable visibilityToggleButtonProps={{ 'aria-label': t('toggleCurrentPassword') }} />}
        {terminal && <Callout>{t(terminal)}</Callout>}
        {attempt.failure && <Callout>{t(attempt.failure.key, { seconds: attempt.failure.seconds })}</Callout>}
        {pendingDecision ? <>
          <Callout kind="notice">{t(attempt.busy ? 'waitForSave' : 'discardTeamDraftHelp')}</Callout>
          <div className="form-actions">
            <Button className="button secondary" type="button" onClick={requestClose}>{t('stay')}</Button>
            <Button className="button secondary" type="button" disabled={attempt.busy} onClick={() => {
              if (blocker.state === 'blocked') blocker.proceed()
              close(!!terminal)
            }}>{t('discard')}</Button>
          </div>
        </> : <div className="form-actions">
          <Button className="button secondary" type="button" data-autofocus={!naming && kind !== 'add' || undefined}
            disabled={attempt.busy} onClick={requestClose}>{t(terminal ? 'closeRefreshTeam' : 'cancel')}</Button>
          {!terminal && <Button className={`button primary${kind === 'disable' || kind === 'remove' ? ' teams-impact' : ''}`} ref={submitButton} type="submit"
            disabled={attempt.busy || attempt.backoff || kind === 'add' && !person || kind === 'rename' && name.trim().normalize('NFC') === initial}>
            {t(attempt.busy ? 'adminSubmitting' : needsPassword ? 'confirmPasswordAction' : title)}
          </Button>}
        </div>}
      </form>
    </div>
  </WorkbenchDialog>
}

function CandidatePicker({ team, snapshot, verify, value, select, disabled, onStale }: {
  team: Team; snapshot: Snapshot; verify: () => Promise<void>; value?: Person; select: (person?: Person) => void
  disabled: boolean; onStale: (message: Message) => void
}) {
  const { t } = useTranslation()
  const [reload, setReload] = useState(0)
  const pages = useTeamPages<string>()
  const load = useCallback((signal: AbortSignal) => identity.teamPeople(team.id, 'candidates', pages.search, pages.cursor, snapshot.csrf, signal),
    [team.id, pages.search, pages.cursor, snapshot.csrf])
  const { value: data, loading, failure } = useTeamRead(load, verify, reload + pages.revision, true)
  useLayoutEffect(() => { if (failure === 'teamChanged') onStale('teamChanged') }, [failure, onStale])
  return <div className="team-candidate-picker">
    <TeamSearch label="findEligibleAccount" pages={pages} disabled={disabled} onSearch={() => select()} />
    <div className="team-candidate-list" ref={pages.scroll} role="region" aria-label={t('eligibleAccounts')} aria-busy={loading} tabIndex={0}>
      {data?.people.length ? <Radio.Group aria-label={t('eligibleAccounts')} value={value?.id ?? ''}
        onChange={(id) => select(data.people.find((person) => person.id === id))}>
        {data.people.map((person) => <Radio key={person.id} value={person.id} disabled={disabled || loading} label={<PersonLabel person={person} />} />)}
      </Radio.Group> : <TeamReadState loading={loading} failure={failure} empty="noCandidates" retry={() => setReload((i) => i + 1)} />}
    </div>
    <TeamPaging label="candidatePages" pages={pages} next={data?.next ?? null} loading={loading || disabled} beforePage={() => select()} />
  </div>
}
