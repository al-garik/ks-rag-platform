import { useCallback, useEffect, useLayoutEffect, useRef, useState, type FormEvent } from 'react'
import { Button, PasswordInput, Radio, TextInput } from '@mantine/core'
import { Link, useBlocker } from 'react-router'
import { useTranslation } from 'react-i18next'
import { identity, newOperationId, validLogin, type LinkKind, type LinkReceipt, type LinkRecord, type Role, type TeamCursor } from '../identity/api'
import { useSecretForm } from '../identity/AccountEntry'
import { useAttempt } from '../identity/Entry'
import { fieldSize, passwordClasses, textClasses } from '../shared/controls'
import type { Message } from '../shared/locale'
import { WorkbenchDialog } from '../shared/overlays'
import { Callout } from '../shared/ui'
import { clearLinkReference, saveLinkReference } from './link-reference'
import { LinkTime, useLinkRead, type LinkProps } from './link-read'

export type LinkIntent = { action: 'issue' } | { action: 'revoke'; row: LinkRecord }
type Choice = { id: string; label: string; hint?: string }

export function LinkDialog({ kind, snapshot, verify, reauthenticate, change, intent, close, committed }: LinkProps & {
  kind: LinkKind; intent: LinkIntent; close: (unknownRef?: string) => void; committed: () => void
}) {
  const { t } = useTranslation()
  const recovery = kind === 'recovery'
  const issuing = intent.action === 'issue'
  const [role, setRole] = useState<Role>('user')
  const [login, setLogin] = useState('')
  const [minutes, setMinutes] = useState('1440')
  const [choice, setChoice] = useState<Choice>()
  const [validation, setValidation] = useState(false)
  const [passwordRequired, requirePassword] = useState(false)
  const [terminal, setTerminal] = useState<{ message: Message; id?: string }>()
  const [receipt, setReceipt] = useState<LinkReceipt>()
  const [discard, setDiscard] = useState(false)
  const operation = useRef<string | undefined>(undefined)
  const submitButton = useRef<HTMLButtonElement>(null)
  const passwordInput = useRef<HTMLInputElement>(null)
  const alive = useRef(false)
  const form = useSecretForm()
  const attempt = useAttempt()
  const needsPassword = (recovery || (issuing && role === 'admin')) && (passwordRequired || !snapshot.fresh)
  const wasPassword = useRef(false)
  const dirty = issuing && (login !== '' || minutes !== '1440' || role !== 'user' || !!choice)
  const blocker = useBlocker(({ currentLocation, nextLocation }) => currentLocation.pathname !== nextLocation.pathname &&
    (attempt.busy || !!receipt || !!terminal?.id || (!terminal && dirty)))
  const leaving = blocker.state === 'blocked'
  const decision = leaving || discard
  const blocked = attempt.busy || decision
  const max = role === 'admin' ? 60 : 10080
  const loginError = (login !== '' || role === 'admin') && !validLogin(login)
  const minutesError = !/^\d{1,5}$/.test(minutes) || Number(minutes) < 15 || Number(minutes) > max
  const title = issuing ? recovery ? 'issueReset' : 'issueInvite' : 'revokeLink'
  useLayoutEffect(() => {
    alive.current = true
    return () => { alive.current = false }
  }, [])
  useLayoutEffect(() => {
    if (!attempt.busy && !terminal && !receipt) {
      if (needsPassword && !wasPassword.current) passwordInput.current?.focus({ preventScroll: true })
      if (!needsPassword && wasPassword.current) submitButton.current?.focus({ preventScroll: true })
      wasPassword.current = needsPassword
    }
  }, [needsPassword, attempt.busy, terminal, receipt])
  useEffect(() => {
    const hide = () => { setReceipt(undefined); close() }
    window.addEventListener('pagehide', hide)
    return () => window.removeEventListener('pagehide', hide)
  }, [close])

  function requestClose() {
    if (attempt.busy) return
    if (leaving) blocker.reset()
    else if (discard) setDiscard(false)
    else if (dirty && !terminal && !receipt) setDiscard(true)
    else close(terminal?.id)
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (blocked || terminal || receipt) return
    if (issuing && (recovery ? !choice : loginError || minutesError)) { setValidation(true); return }
    const input = passwordInput.current
    let sent = false
    await attempt.run(async () => {
      if (needsPassword) {
        if (!input) return
        const value = input.value
        input.value = ''
        await reauthenticate(value)
        if (alive.current) requirePassword(false)
        return
      }
      const id = intent.action === 'revoke' ? intent.row.id : (operation.current ??= newOperationId())
      if (issuing) saveLinkReference(snapshot.account.id, kind, id)
      sent = true
      const result = await change(intent.action === 'revoke' ? { action: 'revoke', kind, id } : {
        action: 'issue', kind, id, fields: recovery ? { target: choice!.id } : { role, team: choice?.id ?? '', login, minutes },
      })
      if (!alive.current) return
      if (issuing) clearLinkReference(snapshot.account.id, kind)
      committed()
      if (result) setReceipt(result)
      else close()
    }, (error) => {
      if (!alive.current) return
      if (issuing && (error.kind === 'freshness' || error.kind === 'invalid')) clearLinkReference(snapshot.account.id, kind)
      if (error.kind === 'freshness') requirePassword(true)
      else if (!sent) attempt.setFailure({ key: !needsPassword && issuing ? 'linkReferenceFailed' : error.kind === 'credentials' ? 'currentPasswordRejected' : 'requestUnavailable' })
      else if (error.kind === 'invalid') setTerminal({ message: 'linkChangeDenied' })
      else setTerminal({ message: issuing ? 'issueUnconfirmed' : 'revokeUnconfirmed', id: operation.current ?? (intent.action === 'revoke' ? intent.row.id : undefined) })
    })
  }
  return <WorkbenchDialog opened busy={attempt.busy} returnFocus={false} title={t(receipt ? 'shareLink' : title)} onClose={requestClose} size="lg">
    {decision && <div className="link-form"><Callout kind="notice">{t(attempt.busy ? 'adminSubmitting' : receipt ? 'discardLinkHelp' : 'leaveLinkHelp')}</Callout>
      <div className="form-actions">
        <Button className="button secondary" type="button" onClick={requestClose} disabled={attempt.busy}>{t('stay')}</Button>
        <Button className="button secondary" disabled={attempt.busy} onClick={() => {
          if (blocker.state === 'blocked') blocker.proceed()
          close(terminal?.id)
        }}>{t('discard')}</Button>
      </div>
    </div>}
    <div hidden={decision}>
      {receipt ? <ShareResult kind={kind} receipt={receipt} close={() => close()} /> : terminal ? <div className="link-form">
        <Callout>{t(terminal.message)} {terminal.id && <code>{terminal.id}</code>}</Callout>
        <div className="form-actions"><Button className="button secondary" onClick={() => close(terminal.id)}>{t('closeLink')}</Button></div>
      </div> : <div className="link-form">
        {issuing ? recovery ? <>
          <p>{t('issueResetHelp')}</p>
          <Picker kind="account" value={choice} select={setChoice} disabled={blocked} snapshot={snapshot} verify={verify} />
        </> : null : <>
          <p><strong><bdi>{intent.row.login ?? t('inviteAnyLogin')}</bdi></strong> · <code>{intent.row.id.slice(0, 8)}</code></p>
          <p>{t('revokeLinkHelp')}</p>
        </>}
        <form ref={form} method="post" className="link-form" onSubmit={(event) => { void submit(event) }} aria-busy={attempt.busy}>
          {issuing && !recovery && <>
            <Radio.Group label={t('role')} description={t('invitationRoleHelp')} value={role} onChange={(value) => {
              const next = value as Role
              setRole(next); setMinutes(next === 'admin' ? '60' : '1440'); setValidation(false)
            }}>
              <div className="link-roles"><Radio value="user" label={t('linkUserRole')} disabled={blocked} />
                <Radio value="admin" label={t('linkAdminRole')} disabled={blocked} /></div>
            </Radio.Group>
            <div className="link-fields">
              <TextInput label={t('username')} description={t(role === 'admin' ? 'privilegedBindHelp' : 'optionalBindHelp')}
                size={fieldSize} classNames={textClasses} value={login} onChange={(e) => setLogin(e.currentTarget.value)}
                error={validation && loginError && t('invalidLinkLogin')} maxLength={64} autoComplete="off" readOnly={blocked} />
              <TextInput label={t('lifetimeMinutes')} description={t('lifetimeRange', { max })} inputMode="numeric" maxLength={5}
                size={fieldSize} classNames={textClasses} value={minutes} onChange={(e) => setMinutes(e.currentTarget.value)}
                error={validation && minutesError && t('lifetimeRange', { max })} readOnly={blocked} />
            </div>
          </>}
          {issuing && !recovery && <Picker kind="team" value={choice} select={setChoice} disabled={blocked} snapshot={snapshot} verify={verify} />}
          {issuing && recovery && validation && !choice && <Callout>{t('selectResetTarget')}</Callout>}
          {needsPassword && <PasswordInput ref={passwordInput} size={fieldSize} classNames={passwordClasses} name="password"
            label={t('currentPassword')} description={t('adminFreshPasswordHelp')} autoComplete="current-password" required readOnly={blocked}
            visibilityToggleFocusable visibilityToggleButtonProps={{ 'aria-label': t('toggleCurrentPassword') }} />}
          {attempt.failure && <Callout>{t(attempt.failure.key, { seconds: attempt.failure.seconds })}</Callout>}
          <div className="form-actions link-submit">
            <Button className="button secondary" type="button" onClick={requestClose} disabled={attempt.busy}>{t('cancel')}</Button>
            <Button className={`button primary${issuing ? '' : ' teams-impact'}`} type="submit" ref={submitButton}
              disabled={blocked || attempt.backoff}>{t(attempt.busy ? 'adminSubmitting' : needsPassword ? 'confirmPasswordAction' : title)}</Button>
          </div>
        </form>
      </div>}
    </div>
  </WorkbenchDialog>
}

function ShareResult({ kind, receipt, close }: { kind: LinkKind; receipt: LinkReceipt; close: () => void }) {
  const { t } = useTranslation()
  const input = useRef<HTMLInputElement>(null)
  const copy = useRef<HTMLButtonElement>(null)
  const [feedback, setFeedback] = useState<Message>()
  const url = `${location.origin}/${kind === 'recovery' ? 'recover' : 'register'}#proof=${receipt.proof}`
  useLayoutEffect(() => { copy.current?.focus({ preventScroll: true }) }, [])
  async function copyLink() {
    try {
      if (navigator.clipboard) { await navigator.clipboard.writeText(url); setFeedback('linkCopied'); return }
      input.current?.focus(); input.current?.select()
      if (document.execCommand('copy')) { setFeedback('linkCopied'); copy.current?.focus(); return }
    } catch { /* clipboard may be unavailable on trusted-LAN HTTP or denied */ }
    input.current?.focus(); input.current?.select()
    setFeedback('copyLinkManually')
  }
  return <div className="link-form">
    <Callout kind="notice">{t('shareLinkHelp')}</Callout>
    <p>{t('linkDeadline')} <LinkTime value={receipt.expires_at} /></p>
    <TextInput ref={input} label={t('oneTimeLink')} size={fieldSize} classNames={textClasses} readOnly spellCheck={false} autoComplete="off" value={url}
      onFocus={(event) => event.currentTarget.select()} />
    <div role="status">{feedback && t(feedback)}</div>
    <div className="form-actions">
      <Button className="button secondary" onClick={close}>{t('closeLink')}</Button>
      <Button className="button primary" ref={copy} onClick={() => { void copyLink() }}>{t('copyLink')}</Button>
    </div>
  </div>
}

function Picker({ kind, value, select, disabled, snapshot, verify }: Pick<LinkProps, 'snapshot' | 'verify'> & {
  kind: 'team' | 'account'; value?: Choice; select: (choice?: Choice) => void; disabled: boolean
}) {
  const { t, i18n } = useTranslation()
  const team = kind === 'team'
  const field = useRef<HTMLInputElement>(null)
  const clear = useRef<HTMLButtonElement>(null)
  const moveFocus = useRef(false)
  useLayoutEffect(() => {
    if (!moveFocus.current) return
    moveFocus.current = false
    const target = value ? clear.current : field.current
    target?.focus({ preventScroll: true })
  }, [value])
  const [draft, setDraft] = useState('')
  const [query, setQuery] = useState<string>()
  const [pages, setPages] = useState<(TeamCursor | string)[]>([])
  const [revision, setRevision] = useState(0)
  const after = pages.at(-1)
  const read = useCallback(async (signal: AbortSignal) => {
    void revision
    if (team) {
      const { teams, next } = await identity.teams(query ?? '', typeof after === 'object' ? after : null, snapshot.csrf, signal)
      return { next, choices: teams.filter((team) => team.active).map(({ id, name, member_count }): Choice => ({ id, label: name,
        hint: t('rosterCount', { count: member_count, total: new Intl.NumberFormat(i18n.language).format(member_count) }) })) }
    }
    const { targets, next } = await identity.recoveryTargets(query ?? '', typeof after === 'string' ? after : '', snapshot.csrf, signal)
    return { next, choices: targets.map(({ id, login, display_name }): Choice => ({ id, label: login, hint: display_name })) }
  }, [team, query, after, snapshot.csrf, revision, t, i18n.language])
  const result = useLinkRead(read, verify, query !== undefined)
  const search = () => { if (!disabled) { setPages([]); setQuery(draft.trim()); setRevision(revision + 1) } }
  return <div className="link-picker" aria-label={t(team ? 'optionalInviteTeam' : 'resetTarget')}>
    <p className="field-label">{t(team ? 'optionalInviteTeam' : 'resetTarget')}</p>
    {value ? <div className="link-picked"><strong><bdi>{value.label}</bdi></strong> {value.hint && <small><bdi>{value.hint}</bdi></small>}
      <Button className="button secondary" type="button" ref={clear} disabled={disabled} onClick={() => { moveFocus.current = true; select(undefined) }}>{t('clearLinkSelection')}</Button>
    </div> : <>
      <div className="link-search">
        <TextInput ref={field} aria-label={t(team ? 'searchTeams' : 'findResetTarget')} placeholder={t(team ? 'searchTeams' : 'findResetTarget')}
          size={fieldSize} classNames={textClasses} value={draft} maxLength={128} disabled={disabled} onChange={(event) => setDraft(event.currentTarget.value)} onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.nativeEvent.isComposing) { event.preventDefault(); search() }
          }} />
        <Button className="button secondary inline-control" type="button" onClick={search} disabled={disabled}>{t('search')}</Button>
      </div>
      {query !== undefined && !result && <p role="status">{t('linksLoading')}</p>}
      {result?.failure && <Callout>{t(result.failure)}</Callout>}
      {result?.value && <>
        <ul className="link-choices">{result.value.choices.map((choice) => <li key={choice.id}>
          <Button className="button secondary" type="button" disabled={disabled} onClick={() => { moveFocus.current = true; select(choice) }}><bdi>{choice.label}</bdi>
            {choice.hint && <small><bdi>{choice.hint}</bdi></small>}</Button>
          {team && !disabled && <Link to={`/admin/teams/${choice.id}`} target="_blank" rel="noopener noreferrer" className="link-inspect-team"
            aria-label={`${t('inspectInviteTeam')}: ${choice.label}`}>
            {t('inspectInviteTeam')}
          </Link>}
        </li>)}</ul>
        {!result.value.choices.length && <p>{t('noLinkChoices')}</p>}
        {(pages.length > 0 || result.value.next) && <div className="links-pages">
          <Button className="button secondary" type="button" disabled={disabled || !pages.length} onClick={() => setPages(pages.slice(0, -1))}>{t('previousPage')}</Button>
          <Button className="button secondary" type="button" disabled={disabled || !result.value.next} onClick={() => {
            if (result.value?.next) setPages([...pages, result.value.next])
          }}>{t('nextPage')}</Button>
        </div>}
      </>}
    </>}
  </div>
}
