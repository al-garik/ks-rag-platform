import { useCallback, useEffect, useLayoutEffect, useRef, useState, type FormEvent, type MouseEvent, type KeyboardEvent, type ReactNode, type RefObject } from 'react'
import { useMergedRef } from '@mantine/hooks'
import { Button, Menu, PasswordInput, TextInput } from '@mantine/core'
import { Link } from 'react-router'
import { useTranslation } from 'react-i18next'
import { identity, IdentityError, type AdminCommand, type AdminDetail, type AdminSearch, type AdminUser, type Role, type Snapshot } from '../identity/api'
import { useSecretForm } from '../identity/AccountEntry'
import { useAttempt } from '../identity/Entry'
import { fieldSize, passwordClasses, textClasses, WorkbenchSelect } from '../shared/controls'
import type { Message } from '../shared/locale'
import { Callout, Icon, type IconName } from '../shared/ui'
import { Help, IconButton, menuClasses, overlayPortal, useFeedback, WorkbenchDialog } from '../shared/overlays'
import { accountName, Avatar } from '../workbench/Avatar'
import { OptionalSplit } from '../workbench/OptionalSplit'
import { detailBounds, listMinimum, usersRoute as URL, type UsersLayout } from './users-layout'

const defaultSearch: AdminSearch = { search: '', role: '', state: '', after: '' }
const roleLabel = (role: Role) => role === 'admin' ? 'adminRole' : 'userRole'
const stateLabel = (active: boolean) => active ? 'accountActive' : 'accountDisabled'
const commandLabel: Record<AdminCommand, Message> = {
  'make-admin': 'makeAdmin', 'make-user': 'makeUser', enable: 'enableAccount', disable: 'disableAccount', 'revoke-sessions': 'revokeSessions',
}
const allowedCommands = (user: AdminUser): AdminCommand[] => [
  user.role === 'admin' ? 'make-user' : 'make-admin', user.active ? 'disable' : 'enable', 'revoke-sessions',
]
const commandIcon: Record<AdminCommand, IconName> = {
  'make-admin': 'account', 'make-user': 'account', enable: 'check', disable: 'close', 'revoke-sessions': 'exit',
}
const readFailure = (error: unknown): Message => {
  const kind = error instanceof IdentityError ? error.kind : 'unavailable'
  return kind === 'missing' ? 'userMissing' : kind === 'unauthenticated' || kind === 'invalid' ? 'adminDenied' : 'usersReadFailed'
}

type AdminProps = {
  snapshot: Snapshot
  verify: () => Promise<void>
  reauthenticate: (password: string) => Promise<void>
  command: (id: string, command: AdminCommand, version: string) => Promise<void>
}
type Result<T> = { value: T; failure?: never } | { value?: never; failure: Message }

function useRead<T>(load: (signal: AbortSignal) => Promise<T>, verify: () => Promise<void>, revision: number, scope: unknown, enabled: boolean) {
  const [result, setResult] = useState<{ load: typeof load; revision: number; scope: unknown; result: Result<T> }>()
  useEffect(() => {
    if (!enabled) return
    const controller = new AbortController()
    void load(controller.signal).then((value) => {
      if (!controller.signal.aborted) setResult({ load, revision, scope, result: { value } })
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return
      const failure = readFailure(error)
      setResult({ load, revision, scope, result: { failure } })
      if (failure === 'adminDenied') void verify()
    })
    return () => controller.abort()
  }, [load, revision, scope, enabled, verify])
  return {
    result: result?.scope === scope ? result?.result : undefined,
    loading: result?.load !== load || result?.revision !== revision,
  }
}

type CommandTarget = { id: string; selected: AdminCommand; source: HTMLElement }
type CommandConfirmation = CommandTarget & { user: AdminDetail['user'] }
export function AdminUsers({ active, id, layout, snapshot, verify, reauthenticate, command }: AdminProps & { active: boolean; id?: string; layout: UsersLayout }) {
  const { t } = useTranslation()
  const toast = useFeedback()
  const [filters, setFilters] = useState<AdminSearch>(defaultSearch)
  const [applied, setApplied] = useState<AdminSearch>(defaultSearch)
  const [previous, setPrevious] = useState<string[]>([])
  const [revision, update] = useState(0)
  const refresh = () => update((value) => value + 1)
  const load = useCallback((signal: AbortSignal) => identity.users(applied, snapshot.csrf, signal), [applied, snapshot.csrf])
  const list = useRead(load, verify, revision, applied, active)
  const [issue, setIssue] = useState<{ id: string; key: Message }>()
  const [checking, setChecking] = useState<CommandTarget>()
  const [confirm, setConfirm] = useState<CommandConfirmation>()
  const confirmation = useRef<CommandConfirmation | undefined>(undefined)
  const [menu, setMenu] = useState<string>()
  const [filterMenu, setFilterMenu] = useState<'role' | 'state'>()
  const awaiting = useRef<AbortController | null>(null)
  const originRoute = useRef(id)
  const listHeading = useRef<HTMLHeadingElement>(null)
  const detailShown = active && !!id && layout.detailOpen
  const listShown = !layout.narrow || !detailShown
  const top = useRef<HTMLDivElement>(null)
  const workspaceRef = useMergedRef(top, layout.ref)
  const table = useRef<HTMLDivElement>(null)
  const focusList = useCallback(() => {
    const link = table.current?.querySelector<HTMLElement>('.user-link[aria-current]')
    ;(link ?? listHeading.current)?.focus({ preventScroll: true })
  }, [])
  const restoreFocus = useRef<HTMLElement | null>(null)
  const wasDetail = useRef(detailShown)
  const wasActive = useRef(false)
  const [reveal, revalidate] = useState(0)

  useLayoutEffect(() => {
    if (!active || id !== originRoute.current) {
      awaiting.current?.abort()
      awaiting.current = null
      setChecking(undefined)
      confirmation.current = undefined
      restoreFocus.current = null
      setConfirm(undefined)
      setMenu(undefined)
    }
    originRoute.current = id
  }, [active, id])
  useLayoutEffect(() => () => {
    awaiting.current?.abort()
    confirmation.current = undefined
  }, [])
  useLayoutEffect(() => {
    if (!active || !listShown) { setMenu(undefined); setFilterMenu(undefined) }
    if (active && ((!detailShown && wasDetail.current) || (!wasActive.current && !detailShown))) focusList()
    if (detailShown && !wasDetail.current) revalidate((value) => value + 1)
    wasDetail.current = detailShown
    wasActive.current = active
  }, [active, detailShown, listShown, focusList])
  useLayoutEffect(() => {
    if (confirm || checking || !restoreFocus.current) return
    const source = restoreFocus.current
    restoreFocus.current = null
    if (!active) return
    if (source.isConnected && source.getClientRects().length) source.focus({ preventScroll: true })
    else if (listShown) focusList()
    else top.current?.querySelector<HTMLElement>('.user-detail-heading')?.focus({ preventScroll: true })
  }, [confirm, checking, active, listShown, focusList])

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setPrevious([])
    setApplied({ ...filters, after: '' })
    if (table.current) table.current.scrollTop = 0
  }
  function goNext(after: string) {
    setPrevious([...previous, applied.after])
    setApplied({ ...applied, after })
    if (table.current) table.current.scrollTop = 0
  }
  function goPrevious() {
    const after = previous.at(-1)
    if (after === undefined) return
    setPrevious(previous.slice(0, -1))
    setApplied({ ...applied, after })
    if (table.current) table.current.scrollTop = 0
  }
  function selectRecord(event: MouseEvent) {
    if (event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) layout.show(true)
  }
  async function prepare(target: CommandTarget) {
    if (!active || awaiting.current || confirmation.current) return
    const controller = new AbortController()
    awaiting.current = controller
    setChecking(target)
    setIssue(undefined)
    try {
      const { user } = await identity.user(target.id, controller.signal)
      if (controller.signal.aborted) return
      if (!allowedCommands(user).includes(target.selected)) {
        setIssue({ id: target.id, key: 'adminTargetChanged' })
        restoreFocus.current = target.source
        refresh()
      } else {
        confirmation.current = { ...target, user }
        setConfirm(confirmation.current)
      }
    } catch (error) {
      if (controller.signal.aborted) return
      const key = readFailure(error)
      setIssue({ id: target.id, key })
      restoreFocus.current = target.source
      if (key === 'adminDenied') void verify()
      refresh()
    } finally {
      if (awaiting.current === controller) {
        awaiting.current = null
        setChecking(undefined)
      }
    }
  }
  function closeCommand(origin: CommandConfirmation) {
    if (confirmation.current !== origin) return
    restoreFocus.current = origin.source
    confirmation.current = undefined
    setConfirm(undefined)
  }
  function completeCommand(origin: CommandConfirmation, kind: 'notice' | 'error', key: Message) {
    if (confirmation.current !== origin) return
    if (kind === 'notice') toast(key)
    else setIssue({ id: origin.id, key })
    closeCommand(origin)
    refresh()
  }

  const feedback = issue && <div className="users-command-state">
    <Callout>{t(issue.key)}</Callout>
    {issue.key !== 'userMissing' && issue.key !== 'adminDenied' && <Button component={Link} to={`${URL}/${issue.id}`} onClick={selectRecord}
      className="button secondary">{t('openUserDetails')}</Button>}
  </div>

  const listContent = <section className="users-list" aria-label={t('users')} hidden={!listShown}>
      <header className="users-heading"><h1 ref={listHeading} tabIndex={-1}>{t('users')}</h1></header>
      <form className="users-toolbar" onSubmit={search}>
        <TextInput size={fieldSize} className="users-search" classNames={textClasses} label={t('searchUsers')} placeholder={t('searchUsersHint')} leftSection={<Icon name="search" />} value={filters.search} maxLength={254}
          onChange={(event) => setFilters({ ...filters, search: event.currentTarget.value })} />
        <WorkbenchSelect className="users-role" label={t('role')}
          dropdownOpened={active && listShown && filterMenu === 'role'} onDropdownOpen={() => setFilterMenu('role')} onDropdownClose={() => setFilterMenu(undefined)}
          value={filters.role || 'all'} data={[{ value: 'all', label: t('allRoles') }, { value: 'admin', label: t('adminRole') }, { value: 'user', label: t('userRole') }]}
          onChange={(value) => setFilters({ ...filters, role: value === 'admin' || value === 'user' ? value : '' })} />
        <WorkbenchSelect className="users-state" label={t('accountState')}
          dropdownOpened={active && listShown && filterMenu === 'state'} onDropdownOpen={() => setFilterMenu('state')} onDropdownClose={() => setFilterMenu(undefined)}
          value={filters.state || 'all'} data={[{ value: 'all', label: t('allStates') }, { value: 'active', label: t('accountActive') }, { value: 'disabled', label: t('accountDisabled') }]}
          onChange={(value) => setFilters({ ...filters, state: value === 'active' || value === 'disabled' ? value : '' })} />
        <Button type="submit" className="button secondary inline-control">{t('search')}</Button>
      </form>
      {listShown && feedback}
      <div className="users-table" ref={table} role="region" aria-label={t('users')} tabIndex={0} aria-busy={list.loading}>
        {list.loading && !list.result ? <p className="users-empty" role="status">{t('loadingUsers')}</p> : list.result?.failure ? <div className="users-feedback">
          <Callout>{t(list.result.failure)}</Callout><Button className="button secondary" onClick={refresh}>{t('retry')}</Button>
        </div> : list.result?.value && (list.result.value.users.length > 0 ? <table>
          <thead><tr><th scope="col">{t('userColumn')}</th><th scope="col" className="users-full-column">{t('role')}</th><th scope="col" className="users-full-column">{t('accountState')}</th><th scope="col"><span className="sr-only">{t('actionsColumn')}</span></th></tr></thead>
          <tbody>{list.result.value.users.map((user) => <UserRow key={user.id} user={user} chosen={id === user.id} selectRecord={selectRecord}
            opened={active && listShown && menu === user.id} open={(open) => setMenu(open ? user.id : undefined)} prepare={prepare} />)}</tbody>
        </table> : <p className="users-empty" role="status">{t('noUsers')}</p>)}
      </div>
      <div className="users-pagination" aria-label={t('userPages')}>
        <span role="status">{checking ? t('checkingTarget') : list.result?.value ? t('usersOnPage', { count: list.result.value.users.length }) : list.loading ? t('loadingUsers') : ''}</span>
        {(previous.length > 0 || list.result?.value?.next) && <div className="paging-actions">
          <Button className="button secondary" disabled={!previous.length || list.loading} onClick={goPrevious}>{t('previousPage')}</Button>
          <Button className="button secondary" disabled={!list.result?.value?.next || list.loading} onClick={() => list.result?.value?.next && goNext(list.result.value.next)}>{t('nextPage')}</Button>
        </div>}
      </div>
    </section>
  const detailContent = id && <div className="detail-slot" hidden={!detailShown}>
      <UserDetail key={id} id={id} revision={revision + reveal} checkOnReveal={detailShown} narrow={layout.narrow}
        refresh={refresh} verify={verify} hide={() => layout.narrow ? layout.backToList() : layout.show(false)} prepare={prepare}>
        {!listShown && checking && <span className="sr-only" role="status">{t('checkingTarget')}</span>}
        {!listShown && feedback}
      </UserDetail>
    </div>
  return <div ref={workspaceRef} className="users-workspace" data-narrow={layout.narrow}>
    <OptionalSplit id="users-regions" label="resizeUserDetails" side="end" mode={!detailShown ? 'primary' : layout.narrow ? 'secondary' : 'split'}
      bounds={detailBounds} primaryMin={listMinimum} preferred={layout.width} onResize={layout.resize} primary={listContent} secondary={detailContent} />
    {active && confirm && <ConfirmCommand selected={confirm.selected} user={confirm.user} snapshot={snapshot} reauthenticate={reauthenticate}
      command={command} close={() => closeCommand(confirm)} complete={(kind, key) => completeCommand(confirm, kind, key)} />}
  </div>
}

function UserRow({ user, chosen, selectRecord, opened, open, prepare }: {
  user: AdminUser; chosen: boolean; selectRecord: (event: MouseEvent) => void; opened: boolean; open: (opened: boolean) => void
  prepare: (target: CommandTarget) => void
}) {
  const { t } = useTranslation()
  const trigger = useRef<HTMLButtonElement>(null)
  function context(event: MouseEvent | KeyboardEvent) {
    if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return
    if ('key' in event && !(event.key === 'ContextMenu' || (event.shiftKey && event.key === 'F10'))) return
    const selection = window.getSelection()
    if ('button' in event && selection && !selection.isCollapsed && selection.containsNode(event.target as Node, true)) return
    event.preventDefault()
    // Mantine treats a keydown outside its two anchors as dismissal. Consume
    // the row shortcut before that document handler sees the opening event.
    if ('key' in event) event.stopPropagation()
    trigger.current?.focus({ preventScroll: true })
    open(true)
  }
  const state = <span className="user-state" data-active={user.active}>{t(stateLabel(user.active))}</span>
  const role = t(roleLabel(user.role))
  return <tr data-selected={chosen || undefined} onContextMenu={context} onKeyDown={context}>
    <td><Link to={`${URL}/${user.id}`} onClick={selectRecord} className="user-link" aria-current={chosen ? 'true' : undefined}>
      <Avatar account={user} /><span><bdi>{accountName(user)}</bdi>{user.profile.display_name && <small>{user.login}</small>}</span>
    </Link><div className="user-compact-meta"><span>{role}</span>{state}</div></td>
    <td className="users-full-column">{role}</td><td className="users-full-column">{state}</td>
    <td><UserMenu user={user} trigger={trigger} opened={opened} open={open} prepare={prepare} onDetails={selectRecord} /></td>
  </tr>
}

function UserMenu({ user, opened, open, trigger, prepare, onDetails }: {
  user: AdminUser; opened: boolean; open: (opened: boolean) => void; trigger: RefObject<HTMLButtonElement | null>
  prepare: (target: CommandTarget) => void; onDetails?: (event: MouseEvent) => void
}) {
  const { t } = useTranslation()
  return <Menu opened={opened} onChange={open} width="max-content" position="bottom-end" portalProps={overlayPortal}
    classNames={menuClasses} transitionProps={{ duration: 0 }} withInitialFocusPlaceholder={false} menuItemTabIndex={0} floatingStrategy="fixed" zIndex={500}>
    <Menu.Target><IconButton ref={trigger} icon="more" tooltipDisabled={opened} label={t('userActions', { login: user.login })} /></Menu.Target>
    <Menu.Dropdown>
      {onDetails && <><Menu.Item component={Link} to={`${URL}/${user.id}`} onClick={onDetails} leftSection={<Icon name="detail" />}>
        {t('openUserDetails')}</Menu.Item><Menu.Divider /></>}
      {allowedCommands(user).map((selected) => <Menu.Item key={selected} leftSection={<Icon name={commandIcon[selected]} />}
        className={selected === 'disable' ? 'danger-command' : undefined} onClick={() => {
          if (trigger.current) prepare({ id: user.id, selected, source: trigger.current })
        }}>{t(commandLabel[selected])}</Menu.Item>)}
    </Menu.Dropdown>
  </Menu>
}

function UserDetail({ id, revision, refresh, verify, checkOnReveal, narrow, hide, prepare, children }: {
  id: string; revision: number; refresh: () => void; verify: AdminProps['verify']; checkOnReveal: boolean; narrow: boolean
  hide: () => void; prepare: (target: CommandTarget) => void; children: ReactNode
}) {
  const { t, i18n } = useTranslation()
  const load = useCallback((signal: AbortSignal) => identity.user(id, signal), [id])
  const { result, loading } = useRead(load, verify, revision, id, checkOnReveal)
  const data = result?.value
  const heading = useRef<HTMLHeadingElement>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  const [menu, setMenu] = useState(false)
  useLayoutEffect(() => {
    if (checkOnReveal) heading.current?.focus({ preventScroll: true })
    else setMenu(false)
  }, [checkOnReveal, id])
  return <aside id="users-detail" className="user-detail" aria-label={t('userDetails')}>
    <header className="panel-heading">
      {narrow ? <button className="back-to-list" type="button" onClick={hide}><Icon name="chevronLeft" />{t('backToUsers')}</button> : <h2>{t('userDetails')}</h2>}
      <div className="detail-tools">
        {data && <UserMenu user={data.user} opened={checkOnReveal && menu} open={setMenu} trigger={trigger} prepare={prepare} />}
        {!narrow && <IconButton icon="close" label={t('hideUserDetails')} onClick={hide} />}
      </div>
    </header>
    {children}
    <div className="user-detail-scroll" aria-busy={loading}>
      <header className="user-detail-title">{data && <Avatar account={data.user} />}<div>
        <h2 ref={heading} className="user-detail-heading" tabIndex={-1}>{data ? <bdi>{accountName(data.user)}</bdi> : t('userDetails')}</h2>
        {data && <p>{data.user.login}</p>}
      </div></header>
      {loading && !data ? <p role="status">{t('loadingUser')}</p> : result?.failure ? <div className="users-feedback">
        <Callout>{t(result.failure)}</Callout>
        {result.failure !== 'userMissing' && <Button className="button secondary" onClick={refresh}>{t('retry')}</Button>}
      </div> : data && <>
        <dl className="detail-grid">
          <dt><span>{t('role')}</span>{checkOnReveal && <Help label={t('platformRoleHelp')}>{t('manageAccountHelp')}</Help>}</dt><dd>{t(roleLabel(data.user.role))}</dd>
          <dt>{t('accountState')}</dt><dd><span className="user-state" data-active={data.user.active}>{t(stateLabel(data.user.active))}</span></dd>
          <dt>{t('contactEmailShort')}</dt><dd>{data.user.profile.contact_email ?? t('notProvided')}</dd>
        </dl>
        <section className="user-memberships">
          <h2>{t('userTeams')}</h2>
          {data.teams.length ? <ul>{data.teams.map((team) => <li key={team.id}>
            <Link to={`/admin/teams/${team.id}`}><bdi>{team.name}</bdi></Link>
            {!team.active && <span className="user-state">{t('teamDisabled')}</span>}
          </li>)}</ul> : <p>{t('noUserTeams')}</p>}
        </section>
        <section className="user-audit">
          <h2>{t('userAudit')}</h2>
          {data.audit.length ? <ul>{data.audit.map((event, index) => <li key={`${event.at}-${index}`}>
            <strong>{t(event.action === 'role-change' ? (event.role === 'admin' ? 'auditRoleAdmin' : 'auditRoleUser') :
              event.action === 'account-disable' ? 'auditDisabled' : event.action === 'account-enable' ? 'auditEnabled' : 'auditRevoked')}</strong>
            <span>{event.actor} · <time dateTime={event.at}>{new Intl.DateTimeFormat(i18n.language, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(event.at))}</time></span>
          </li>)}</ul> : <p>{t('noUserAudit')}</p>}
        </section>
      </>}
    </div>
  </aside>
}

function ConfirmCommand({ selected, user, snapshot, reauthenticate, command, close, complete }: Pick<AdminProps, 'snapshot' | 'reauthenticate' | 'command'> & {
  selected: AdminCommand; user: AdminUser & { version: string }; close: () => void; complete: (kind: 'notice' | 'error', key: Message) => void
}) {
  const { t } = useTranslation()
  const attempt = useAttempt()
  const form = useSecretForm()
  const [requirePassword, setRequirePassword] = useState(false)
  const verifyPassword = requirePassword || !snapshot.fresh
  const self = snapshot.account.id === user.id
  const help = selected === 'enable' ? 'enableHelp' : selected === 'disable' ? 'disableHelp' : selected === 'revoke-sessions' ? 'revokeHelp' : 'roleChangeHelp'

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const input = event.currentTarget.elements.namedItem('password') as HTMLInputElement | null
    await attempt.run(async () => {
      if (verifyPassword && input) {
        const password = input.value
        input.value = ''
        await reauthenticate(password)
        setRequirePassword(false)
        return
      }
      if (verifyPassword) return
      await command(user.id, selected, user.version)
      complete('notice', 'adminChangeSaved')
    }, (error) => {
      if (error.kind === 'freshness') {
        setRequirePassword(true)
      } else if (error.kind === 'account-changed' || error.kind === 'missing') {
        complete('error', error.kind === 'missing' ? 'userMissing' : 'adminTargetChanged')
      } else if (error.kind === 'invalid' || error.kind === 'unauthenticated') {
        complete('error', 'adminDenied')
      } else if (!verifyPassword && error.kind === 'unavailable') {
        complete('error', 'adminNotConfirmed')
      } else {
        attempt.setFailure({ key: error.kind === 'last-admin' ? 'lastAdmin' : error.kind === 'credentials' ? 'currentPasswordRejected'
          : 'requestUnavailable' })
        input?.focus()
      }
    })
  }

  return <WorkbenchDialog busy={attempt.busy} opened onClose={close} returnFocus={false} title={t(commandLabel[selected])}>
    <p className="command-target"><bdi>{accountName(user)}</bdi>{user.profile.display_name && <small>{user.login}</small>}</p>
    <p>{t(help)}</p>
    {self && selected !== 'enable' && <p className="self-effect">{t('adminSelfEffect')}</p>}
    <form method="post" ref={form} onSubmit={(event) => { void submit(event) }} className="command-form" aria-busy={attempt.busy}>
      {verifyPassword && <PasswordInput size={fieldSize} classNames={passwordClasses} name="password" label={t('currentPassword')}
        description={t('adminFreshPasswordHelp')} autoComplete="current-password" required readOnly={attempt.busy}
        visibilityToggleFocusable visibilityToggleButtonProps={{ 'aria-label': t('toggleCurrentPassword') }} />}
      {attempt.failure && <Callout>{t(attempt.failure.key, { seconds: attempt.failure.seconds })}</Callout>}
      <div className="form-actions">
        <Button className="button secondary" type="button" data-autofocus disabled={attempt.busy} onClick={close}>{t('cancel')}</Button>
        <Button className="button primary" type="submit" disabled={attempt.busy || attempt.backoff}>
          {t(attempt.busy ? 'adminSubmitting' : verifyPassword ? 'confirmPasswordAction' : commandLabel[selected])}
        </Button>
      </div>
    </form>
  </WorkbenchDialog>
}
