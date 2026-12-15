import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Button, Modal, PasswordInput, TextInput } from '@mantine/core'
import { Link, useParams } from 'react-router'
import { useTranslation } from 'react-i18next'
import { identity, IdentityError, type AdminCommand, type AdminSearch, type AdminUser, type Role, type Snapshot } from '../identity/api'
import { useSecretForm } from '../identity/AccountEntry'
import { passwordClasses, textClasses, useAttempt } from '../identity/Entry'
import type { Message } from '../shared/locale'
import { Callout, Heading, Icon } from '../shared/ui'
import { accountName, Avatar } from '../workbench/Avatar'

const URL = '/admin/users'
const defaultSearch: AdminSearch = { search: '', role: '', state: '', after: '' }
const roleLabel = (role: Role) => role === 'admin' ? 'adminRole' : 'userRole'
const stateLabel = (active: boolean) => active ? 'accountActive' : 'accountDisabled'
const commandLabel: Record<AdminCommand, Message> = {
  'make-admin': 'makeAdmin', 'make-user': 'makeUser', enable: 'enableAccount', disable: 'disableAccount', 'revoke-sessions': 'revokeSessions',
}

type AdminProps = {
  snapshot: Snapshot
  verify: () => Promise<void>
  reauthenticate: (password: string) => Promise<void>
  command: (id: string, command: AdminCommand, version: string) => Promise<void>
}

function useRead<T>(load: (signal: AbortSignal) => Promise<T>, verify: () => Promise<void>, revision: number) {
  const [result, setResult] = useState<{ load: typeof load; revision: number; value?: T; failure?: Message }>()
  useEffect(() => {
    const controller = new AbortController()
    void load(controller.signal).then((value) => {
      if (!controller.signal.aborted) setResult({ load, revision, value })
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return
      const kind = error instanceof IdentityError ? error.kind : 'unavailable'
      setResult({ load, revision, failure: kind === 'missing' ? 'userMissing' : kind === 'invalid' ? 'adminDenied' : 'usersReadFailed' })
      if (kind === 'unauthenticated' || kind === 'invalid') void verify()
    })
    return () => controller.abort()
  }, [load, revision, verify])
  return result?.load === load && result.revision === revision ? result : undefined
}

export function AdminUsers({ snapshot, verify, reauthenticate, command }: AdminProps) {
  const { t } = useTranslation()
  const { id } = useParams()
  const [filters, setFilters] = useState<AdminSearch>(defaultSearch)
  const [applied, setApplied] = useState<AdminSearch>(defaultSearch)
  const [previous, setPrevious] = useState<string[]>([])
  const [revision, update] = useState(0)
  const refresh = () => update((value) => value + 1)
  const load = useCallback((signal: AbortSignal) => identity.users(applied, snapshot.csrf, signal), [applied, snapshot.csrf])
  const list = useRead(load, verify, revision)
  const [notice, setNotice] = useState<{ id: string; kind: 'notice' | 'error'; key: Message }>()

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setPrevious([])
    setApplied({ ...filters, after: '' })
  }
  function goNext(after: string) {
    setPrevious([...previous, applied.after])
    setApplied({ ...applied, after })
  }
  function goPrevious() {
    const after = previous.at(-1)
    if (after === undefined) return
    setPrevious(previous.slice(0, -1))
    setApplied({ ...applied, after })
  }

  return <div className={`users-workspace${id ? ' has-user-detail' : ''}`}>
    <section className="users-list" aria-label={t('users')}>
      <header className="task-heading"><Heading key={id ? 'selection' : 'list'} focus={!id}>{t('users')}</Heading><p>{t('usersIntro')}</p></header>
      <form className="users-toolbar" onSubmit={search}>
        <TextInput classNames={textClasses} label={t('searchUsers')} placeholder={t('searchUsersHint')} value={filters.search} maxLength={254}
          onChange={(event) => setFilters({ ...filters, search: event.currentTarget.value })} />
        <label>{t('role')}<select className="select" value={filters.role} onChange={(event) => setFilters({ ...filters, role: event.currentTarget.value as AdminSearch['role'] })}>
          <option value="">{t('allRoles')}</option><option value="admin">{t('adminRole')}</option><option value="user">{t('userRole')}</option>
        </select></label>
        <label>{t('accountState')}<select className="select" value={filters.state} onChange={(event) => setFilters({ ...filters, state: event.currentTarget.value as AdminSearch['state'] })}>
          <option value="">{t('allStates')}</option><option value="active">{t('accountActive')}</option><option value="disabled">{t('accountDisabled')}</option>
        </select></label>
        <Button type="submit" className="button secondary">{t('search')}</Button>
      </form>
      {!list ? <p role="status">{t('loadingUsers')}</p> : list.failure ? <div className="users-feedback">
        <Callout>{t(list.failure)}</Callout><Button className="button secondary" onClick={refresh}>{t('retry')}</Button>
      </div> : list.value && <>
        {list.value.users.length > 0 ? <div className="users-table"><table>
          <thead><tr><th scope="col">{t('userRole')}</th><th scope="col">{t('role')}</th><th scope="col">{t('accountState')}</th></tr></thead>
          <tbody>{list.value.users.map((user) => <UserRow key={user.id} user={user} chosen={id === user.id} />)}</tbody>
        </table></div> : <p className="users-empty" role="status">{t('noUsers')}</p>}
        <div className="users-pagination" aria-label={t('userPages')}>
          <span role="status">{t('usersOnPage', { count: list.value.users.length })}</span>
          {(previous.length > 0 || list.value.next) && <div className="form-actions">
            <Button className="button secondary" disabled={!previous.length} onClick={goPrevious}>{t('previousPage')}</Button>
            <Button className="button secondary" disabled={!list.value.next} onClick={() => list.value?.next && goNext(list.value.next)}>{t('nextPage')}</Button>
          </div>}
        </div>
      </>}
    </section>
    {id && <UserDetail key={id} id={id} revision={revision} refresh={refresh} verify={verify} snapshot={snapshot}
      command={command} reauthenticate={reauthenticate} notice={notice?.id === id ? notice : undefined}
      setNotice={(kind, key) => setNotice({ id, kind, key })} />}
  </div>
}

function UserRow({ user, chosen }: { user: AdminUser; chosen: boolean }) {
  const { t } = useTranslation()
  return <tr data-selected={chosen || undefined}>
    <td><Link to={`${URL}/${user.id}`} className="user-link" aria-current={chosen ? 'page' : undefined}>
      <Avatar account={user} /><span><bdi>{accountName(user)}</bdi>{user.profile.display_name && <small>{user.login}</small>}</span>
    </Link></td>
    <td>{t(roleLabel(user.role))}</td><td><span className="user-state" data-active={user.active}>{t(stateLabel(user.active))}</span></td>
  </tr>
}

function UserDetail({ id, revision, refresh, verify, snapshot, command, reauthenticate, notice, setNotice }: AdminProps & {
  id: string; revision: number; refresh: () => void
  notice?: { kind: 'notice' | 'error'; key: Message }; setNotice: (kind: 'notice' | 'error', key: Message) => void
}) {
  const { t, i18n } = useTranslation()
  const load = useCallback((signal: AbortSignal) => identity.user(id, signal), [id])
  const result = useRead(load, verify, revision)
  const data = result?.value
  const [selected, select] = useState<AdminCommand>()
  return <aside className="user-detail" aria-label={t('userDetails')}>
    <div className="user-detail-nav"><Link to={URL}><Icon name="chevronLeft" />{t('backToUsers')}</Link></div>
    {notice && <Callout kind={notice.kind}>{t(notice.key)}</Callout>}
    {!result ? <><Heading focus>{t('userDetails')}</Heading><p role="status">{t('loadingUser')}</p></> : result.failure ? <>
      <Heading focus>{t('userDetails')}</Heading><Callout>{t(result.failure)}</Callout>
      {result.failure !== 'userMissing' && <Button className="button secondary" onClick={refresh}>{t('retry')}</Button>}
    </> : data && <>
      <header className="user-detail-title"><Avatar account={data.user} /><div>
        <Heading focus><bdi>{accountName(data.user)}</bdi></Heading><p>{data.user.login}</p>
      </div></header>
      <dl className="detail-grid">
        <dt>{t('role')}</dt><dd>{t(roleLabel(data.user.role))}</dd>
        <dt>{t('accountState')}</dt><dd>{t(stateLabel(data.user.active))}</dd>
        <dt>{t('contactEmailShort')}</dt><dd>{data.user.profile.contact_email ?? t('notProvided')}</dd>
      </dl>
      <section className="task-section">
        <h2>{t('manageAccount')}</h2><p>{t('manageAccountHelp')}</p>
        <div className="user-actions">
          <Button className="button secondary" onClick={() => select(data.user.role === 'admin' ? 'make-user' : 'make-admin')}>
            {t(data.user.role === 'admin' ? 'makeUser' : 'makeAdmin')}
          </Button>
          <Button className={`button secondary${data.user.active ? ' caution' : ''}`} onClick={() => select(data.user.active ? 'disable' : 'enable')}>
            {t(data.user.active ? 'disableAccount' : 'enableAccount')}
          </Button>
          <Button className="button secondary" onClick={() => select('revoke-sessions')}>{t('revokeSessions')}</Button>
        </div>
      </section>
      <section className="task-section user-audit">
        <h2>{t('userAudit')}</h2><p>{t('userAuditHelp')}</p>
        {data.audit.length ? <ul>{data.audit.map((event, index) => <li key={`${event.at}-${index}`}>
          <strong>{t(event.action === 'role-change' ? (event.role === 'admin' ? 'auditRoleAdmin' : 'auditRoleUser') :
            event.action === 'account-disable' ? 'auditDisabled' : event.action === 'account-enable' ? 'auditEnabled' : 'auditRevoked')}</strong>
          <span>{event.actor} · <time dateTime={event.at}>{new Intl.DateTimeFormat(i18n.language, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(event.at))}</time></span>
        </li>)}</ul> : <p>{t('noUserAudit')}</p>}
      </section>
      {selected && <ConfirmCommand selected={selected} user={data.user} snapshot={snapshot} reauthenticate={reauthenticate} command={command}
        close={() => select(undefined)} complete={(kind, key) => { select(undefined); setNotice(kind, key); refresh() }} />}
    </>}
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
      } else if (!verifyPassword && error.kind === 'unavailable') {
        complete('error', 'adminNotConfirmed')
      } else {
        attempt.setFailure({ key: error.kind === 'last-admin' ? 'lastAdmin' : error.kind === 'credentials' ? 'currentPasswordRejected'
          : error.kind === 'invalid' ? 'adminDenied' : 'requestUnavailable' })
        input?.focus()
      }
    })
  }

  return <Modal closeButtonProps={{ 'aria-label': t('closeDialog') }} closeOnEscape={!attempt.busy} closeOnClickOutside={!attempt.busy} withCloseButton={!attempt.busy}
    opened onClose={close} title={t(commandLabel[selected])} centered classNames={{ content: 'task-dialog' }}>
    <p className="command-target"><bdi>{accountName(user)}</bdi>{user.profile.display_name && <small>{user.login}</small>}</p>
    <p>{t(help)}</p>
    {self && selected !== 'enable' && <p className="self-effect">{t('adminSelfEffect')}</p>}
    <form method="post" ref={form} onSubmit={(event) => { void submit(event) }} className="command-form" aria-busy={attempt.busy}>
      {verifyPassword && <PasswordInput classNames={passwordClasses} name="password" label={t('currentPassword')}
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
  </Modal>
}
