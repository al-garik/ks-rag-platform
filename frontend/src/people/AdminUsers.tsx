import { useCallback, useEffect, useLayoutEffect, useRef, useState, type FormEvent, type MouseEvent, type KeyboardEvent, type ReactNode, type RefObject } from 'react'
import { Button, Menu, PasswordInput, Table, TextInput } from '@mantine/core'
import { Link, useLocation, useNavigate } from 'react-router'
import { useTranslation } from 'react-i18next'
import { identity, IdentityError, type AdminCommand, type AdminDetail, type AdminSearch, type AdminUser, type Role, type Snapshot } from '../identity/api'
import { useSecretForm } from '../identity/AccountEntry'
import { useAttempt } from '../identity/Entry'
import { fieldSize, passwordClasses, textClasses, WorkbenchSelect } from '../shared/controls'
import type { Message } from '../shared/locale'
import { Callout, Icon, type IconName } from '../shared/ui'
import { Help, IconButton, menuClasses, overlayPortal, useFeedback, WorkbenchDialog, WorkbenchDrawer } from '../shared/overlays'
import { accountName, Avatar } from '../workbench/Avatar'
import { usersRoute as URL } from './users-layout'
import { DataSurface, DataTable, ListMessage, PageHeading, RecordLabel, StatusBadge } from '../shared/composition'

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
  return kind === 'missing' ? 'userMissing' : kind === 'unauthenticated' || kind === 'denied' || kind === 'invalid' ? 'adminDenied' : 'usersReadFailed'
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
export function AdminUsers({ active, id, snapshot, verify, reauthenticate, command }: AdminProps & { active: boolean; id?: string }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { state: locationState } = useLocation()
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
  const detailShown = active && !!id && list.result?.failure !== 'adminDenied'
  const workspace = useRef<HTMLDivElement>(null)
  const table = useRef<HTMLDivElement>(null)
  const detailOrigin = useRef<HTMLElement | null>(null)
  const focusList = useCallback((closedId?: string) => {
    const source = detailOrigin.current
    const visibleSource = source?.isConnected && source.getClientRects().length ? source : undefined
    const link = closedId && [...(table.current?.querySelectorAll<HTMLAnchorElement>('.user-link') ?? [])]
      .find(anchor => anchor.pathname === `${URL}/${closedId}`)
    ;(visibleSource || link || listHeading.current)?.focus({ preventScroll: true })
    detailOrigin.current = null
  }, [])
  const restoreFocus = useRef<HTMLElement | null>(null)
  const previousDetail = useRef<string | undefined>(undefined)
  const wasActive = useRef(false)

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
    if (!active || detailShown) { setMenu(undefined); setFilterMenu(undefined) }
    if (active && !detailShown && (previousDetail.current || !wasActive.current)) focusList(previousDetail.current)
    previousDetail.current = detailShown ? id : undefined
    wasActive.current = active
  }, [active, detailShown, id, focusList])
  useLayoutEffect(() => {
    if (confirm || checking || !restoreFocus.current) return
    const source = restoreFocus.current
    restoreFocus.current = null
    if (!active) return
    if (source.isConnected && source.getClientRects().length) source.focus({ preventScroll: true })
    else if (!detailShown) focusList()
    else document.querySelector<HTMLElement>('.user-detail-heading')?.focus({ preventScroll: true })
  }, [confirm, checking, active, detailShown, focusList])

  function closeDetails() {
    if (locationState?.fromUsersList === true) void navigate(-1)
    else void navigate(URL, { replace: true })
  }
  function selectRecord(event: MouseEvent<HTMLElement>, origin?: HTMLElement) {
    if (event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
      detailOrigin.current = origin ?? event.currentTarget
    }
  }

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setPrevious([])
    setApplied({ ...filters, after: '' })
    if (workspace.current) workspace.current.scrollTop = 0
  }
  function goNext(after: string) {
    setPrevious([...previous, applied.after])
    setApplied({ ...applied, after })
    if (workspace.current) workspace.current.scrollTop = 0
  }
  function goPrevious() {
    const after = previous.at(-1)
    if (after === undefined) return
    setPrevious(previous.slice(0, -1))
    setApplied({ ...applied, after })
    if (workspace.current) workspace.current.scrollTop = 0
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
    {issue.key !== 'userMissing' && issue.key !== 'adminDenied' && issue.id !== id && <Button component={Link} to={`${URL}/${issue.id}`}
      state={{ fromUsersList: !id }} onClick={selectRecord} className="button secondary">{t('openUserDetails')}</Button>}
  </div>
  const paging = <>
    <span role="status">{checking ? t('checkingTarget') : list.result?.value ? t('usersOnPage', { count: list.result.value.users.length }) : list.loading ? t('loadingUsers') : ''}</span>
    {(previous.length > 0 || list.result?.value?.next) && <div className="paging-actions">
      <Button className="button secondary" disabled={!previous.length || list.loading} onClick={goPrevious}>{t('previousPage')}</Button>
      <Button className="button secondary" disabled={!list.result?.value?.next || list.loading} onClick={() => list.result?.value?.next && goNext(list.result.value.next)}>{t('nextPage')}</Button>
    </div>}
  </>
  return <div ref={workspace} className="admin-workspace"><div className="admin-inset"><div className="admin-page">
    <PageHeading title={t('users')} description={t('usersPageHelp')} icon="users" headingRef={listHeading} />
    {!detailShown && feedback}
    <DataSurface title={t('accountsDirectory')} footer={list.result?.value && paging}>
      <form className="users-toolbar" onSubmit={search}>
        <TextInput size={fieldSize} className="users-search" classNames={textClasses} label={t('searchUsers')} placeholder={t('searchUsersHint')} leftSection={<Icon name="search" />} value={filters.search} maxLength={254}
          onChange={(event) => setFilters({ ...filters, search: event.currentTarget.value })} />
        <WorkbenchSelect className="users-role" label={t('role')}
          dropdownOpened={active && !detailShown && filterMenu === 'role'} onDropdownOpen={() => setFilterMenu('role')} onDropdownClose={() => setFilterMenu(undefined)}
          value={filters.role || 'all'} data={[{ value: 'all', label: t('allRoles') }, { value: 'admin', label: t('adminRole') }, { value: 'user', label: t('userRole') }]}
          onChange={(value) => setFilters({ ...filters, role: value === 'admin' || value === 'user' ? value : '' })} />
        <WorkbenchSelect className="users-state" label={t('accountState')}
          dropdownOpened={active && !detailShown && filterMenu === 'state'} onDropdownOpen={() => setFilterMenu('state')} onDropdownClose={() => setFilterMenu(undefined)}
          value={filters.state || 'all'} data={[{ value: 'all', label: t('allStates') }, { value: 'active', label: t('accountActive') }, { value: 'disabled', label: t('accountDisabled') }]}
          onChange={(value) => setFilters({ ...filters, state: value === 'active' || value === 'disabled' ? value : '' })} />
        <Button type="submit" className="button secondary inline-control">{t('search')}</Button>
      </form>
      <div className="users-table" ref={table} aria-busy={list.loading}>
        {list.loading && !list.result ? <ListMessage>{t('loadingUsers')}</ListMessage> : list.result?.failure ? <ListMessage status={false}>
          <div className="users-feedback"><Callout>{t(list.result.failure)}</Callout>{list.result.failure !== 'adminDenied' && <Button className="button secondary" onClick={refresh}>{t('retry')}</Button>}</div>
        </ListMessage> : list.result?.value && (list.result.value.users.length > 0 ? <DataTable aria-label={t('users')}>
          <Table.Thead><Table.Tr><Table.Th scope="col">{t('userColumn')}</Table.Th><Table.Th scope="col" className="secondary-column">{t('role')}</Table.Th>
            <Table.Th scope="col" className="secondary-column">{t('accountState')}</Table.Th><Table.Th scope="col" className="row-action"><span className="sr-only">{t('actionsColumn')}</span></Table.Th></Table.Tr></Table.Thead>
          <Table.Tbody>{list.result.value.users.map((user) => <UserRow key={user.id} user={user} chosen={id === user.id} selectRecord={selectRecord}
            opened={active && !detailShown && menu === user.id} open={(open) => setMenu(open ? user.id : undefined)} prepare={prepare} />)}</Table.Tbody>
        </DataTable> : <ListMessage><div className="users-feedback"><p>{t('noUsers')}</p>
          {!!(applied.search || applied.role || applied.state) && <Button className="button secondary" onClick={() => {
            setFilters(defaultSearch); setApplied(defaultSearch); setPrevious([])
            workspace.current?.querySelector<HTMLInputElement>('.users-search input')?.focus()
          }}>{t('clearFilters')}</Button>}</div></ListMessage>)}
      </div>
    </DataSurface>
    <WorkbenchDrawer opened={detailShown} title={t('userDetails')} closeLabel={t('hideUserDetails')} onClose={closeDetails}
      returnFocus={false} trapFocus={!confirm} closeOnEscape={!confirm} closeOnClickOutside={!confirm}>
      {detailShown && id && <UserDetail key={id} id={id} revision={revision} refresh={refresh} verify={verify} prepare={prepare}>
        {checking && <span className="sr-only" role="status">{t('checkingTarget')}</span>}{feedback}
      </UserDetail>}
    </WorkbenchDrawer>
    {active && list.result?.failure !== 'adminDenied' && confirm && <ConfirmCommand selected={confirm.selected} user={confirm.user} snapshot={snapshot} reauthenticate={reauthenticate}
      command={command} close={() => closeCommand(confirm)} complete={(kind, key) => completeCommand(confirm, kind, key)} />}
  </div></div></div>
}

function UserRow({ user, chosen, selectRecord, opened, open, prepare }: {
  user: AdminUser; chosen: boolean; selectRecord: (event: MouseEvent<HTMLElement>, origin?: HTMLElement) => void; opened: boolean; open: (opened: boolean) => void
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
  const state = <StatusBadge tone={user.active ? 'positive' : 'neutral'}>{t(stateLabel(user.active))}</StatusBadge>
  const role = t(roleLabel(user.role))
  return <Table.Tr data-selected={chosen || undefined} onContextMenu={context} onKeyDown={context}>
    <Table.Td><Link to={`${URL}/${user.id}`} state={{ fromUsersList: true }} onClick={selectRecord} className="user-link record-link" aria-current={chosen ? 'true' : undefined}>
      <RecordLabel title={accountName(user)} detail={user.profile.display_name && user.login} emblem={<Avatar account={user} />} />
    </Link><div className="user-compact-meta"><span>{role}</span>{state}</div></Table.Td>
    <Table.Td className="secondary-column">{role}</Table.Td><Table.Td className="secondary-column">{state}</Table.Td>
    <Table.Td className="row-action"><UserMenu user={user} trigger={trigger} opened={opened} open={open} prepare={prepare} onDetails={selectRecord} /></Table.Td>
  </Table.Tr>
}

function UserMenu({ user, opened, open, trigger, prepare, onDetails }: {
  user: AdminUser; opened: boolean; open: (opened: boolean) => void; trigger: RefObject<HTMLButtonElement | null>
  prepare: (target: CommandTarget) => void; onDetails?: (event: MouseEvent<HTMLElement>, origin?: HTMLElement) => void
}) {
  const { t } = useTranslation()
  return <Menu opened={opened} onChange={open} width="max-content" position="bottom-end" portalProps={overlayPortal}
    classNames={menuClasses} transitionProps={{ duration: 0 }} withInitialFocusPlaceholder={false} menuItemTabIndex={0} floatingStrategy="fixed" zIndex={500}>
    <Menu.Target><IconButton ref={trigger} icon="more" tooltipDisabled={opened} label={t('userActions', { login: user.login })} /></Menu.Target>
    <Menu.Dropdown>
      {onDetails && <><Menu.Item component={Link} to={`${URL}/${user.id}`} state={{ fromUsersList: true }} onClick={(event) => onDetails(event, trigger.current ?? undefined)} leftSection={<Icon name="detail" />}>
        {t('openUserDetails')}</Menu.Item><Menu.Divider /></>}
      {allowedCommands(user).map((selected) => <Menu.Item key={selected} leftSection={<Icon name={commandIcon[selected]} />}
        className={selected === 'disable' ? 'danger-command' : undefined} onClick={() => {
          if (trigger.current) prepare({ id: user.id, selected, source: trigger.current })
        }}>{t(commandLabel[selected])}</Menu.Item>)}
    </Menu.Dropdown>
  </Menu>
}

function UserDetail({ id, revision, refresh, verify, prepare, children }: {
  id: string; revision: number; refresh: () => void; verify: AdminProps['verify']
  prepare: (target: CommandTarget) => void; children: ReactNode
}) {
  const { t, i18n } = useTranslation()
  const load = useCallback((signal: AbortSignal) => identity.user(id, signal), [id])
  const { result, loading } = useRead(load, verify, revision, id, true)
  const data = result?.value
  const trigger = useRef<HTMLButtonElement>(null)
  const [menu, setMenu] = useState(false)
  return <div className="user-detail" aria-busy={loading}>
    <div className="user-detail-title">
      {data && <Avatar account={data.user} />}
      <div>
        <h2 className="user-detail-heading" tabIndex={-1}>{data ? <bdi>{accountName(data.user)}</bdi> : t('userColumn')}</h2>
        {data?.user.profile.display_name && <p><bdi>{data.user.login}</bdi></p>}
      </div>
      {data && <UserMenu user={data.user} opened={menu} open={setMenu} trigger={trigger} prepare={prepare} />}
    </div>
    {children}
      {loading && !data ? <p role="status">{t('loadingUser')}</p> : result?.failure ? <div className="users-feedback">
        <Callout>{t(result.failure)}</Callout>
        {result.failure !== 'userMissing' && <Button className="button secondary" onClick={refresh}>{t('retry')}</Button>}
      </div> : data && <>
        <dl className="detail-grid">
          <dt><span>{t('role')}</span><Help label={t('platformRoleHelp')}>{t('manageAccountHelp')}</Help></dt><dd>{t(roleLabel(data.user.role))}</dd>
          <dt>{t('accountState')}</dt><dd><StatusBadge tone={data.user.active ? 'positive' : 'neutral'}>{t(stateLabel(data.user.active))}</StatusBadge></dd>
          <dt>{t('contactEmailShort')}</dt><dd>{data.user.profile.contact_email ?? t('notProvided')}</dd>
        </dl>
        <section className="user-memberships">
          <h2>{t('userTeams')}</h2>
          {data.teams.length ? <ul>{data.teams.map((team) => <li key={team.id}>
            <Link to={`/admin/teams/${team.id}`}><bdi>{team.name}</bdi></Link>
            {!team.active && <StatusBadge>{t('teamDisabled')}</StatusBadge>}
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
        <Button className={selected === 'disable' && !verifyPassword ? 'button danger' : 'button primary'} color={selected === 'disable' && !verifyPassword ? 'red' : undefined} type="submit" disabled={attempt.busy || attempt.backoff}>
          {t(attempt.busy ? 'adminSubmitting' : verifyPassword ? 'confirmPasswordAction' : commandLabel[selected])}
        </Button>
      </div>
    </form>
  </WorkbenchDialog>
}
