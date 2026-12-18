import { useCallback, useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent, type MouseEvent, type ReactNode, type RefObject } from 'react'
import { Button, Menu } from '@mantine/core'
import { Link, useNavigate } from 'react-router'
import { useTranslation } from 'react-i18next'
import { identity, type Person, type Snapshot, type Team, type TeamAudit, type TeamChange, type TeamCursor } from '../identity/api'
import type { Message } from '../shared/locale'
import { Help, IconButton, menuClasses, overlayPortal, useFeedback } from '../shared/overlays'
import { Callout, Icon } from '../shared/ui'
import { TeamDialog, teamCommandLabel, type TeamIntent } from './TeamDialog'
import { PersonLabel, StateLabel, TeamPaging, TeamReadState, TeamSearch, useTeamPages, useTeamRead } from './teams-read'
import './teams.css'

export const teamsRoute = '/admin/teams'
const notice: Record<TeamIntent['kind'], Message> = {
  create: 'teamCreated', rename: 'teamRenamed', disable: 'teamDisabledNotice', enable: 'teamEnabledNotice', add: 'memberAdded', remove: 'memberRemoved',
}
const auditLabel: Record<TeamAudit['action'], Message> = {
  'team-create': 'teamCreated', 'team-rename': 'teamRenamed', 'team-enable': 'teamEnabledNotice', 'team-disable': 'teamDisabledNotice',
  'member-add': 'memberAdded', 'member-remove': 'memberRemoved',
}

type TeamsDataProps = { snapshot: Snapshot; verify: () => Promise<void>; revision: number; refresh: () => void; active: boolean; edit: (intent: TeamIntent) => void }

export function AdminTeams({ active, id, snapshot, verify, reauthenticate, change }: {
  active: boolean; id?: string; snapshot: Snapshot; verify: () => Promise<void>
  reauthenticate: (password: string) => Promise<void>; change: (command: TeamChange) => Promise<string>
}) {
  const navigate = useNavigate()
  const toast = useFeedback()
  const [revision, update] = useState(0)
  const [intent, edit] = useState<TeamIntent>()
  const heading = useRef<HTMLHeadingElement>(null)
  const [lastOpened, remember] = useState<string>()
  const selected = id ?? lastOpened
  const scope = useRef({ active, id })
  const restore = useRef<HTMLElement | null>(null)
  const openCreated = useRef<string | null>(null)
  useEffect(() => {
    if (!active || intent || !openCreated.current) return
    const id = openCreated.current
    openCreated.current = null
    // Let the closed dialog unregister its dirty-navigation blocker first.
    void navigate(`${teamsRoute}/${id}`)
  }, [active, intent, navigate])
  useLayoutEffect(() => {
    if (active && id) remember(id)
    if (!active || scope.current.id !== id) { edit(undefined); restore.current = null }
    scope.current = { active, id }
  }, [active, id])
  useLayoutEffect(() => {
    if (!intent && restore.current) {
      const element = restore.current
      restore.current = null
      if (active && element.getClientRects().length) element.focus({ preventScroll: true })
      if (active && document.activeElement !== element) heading.current?.focus({ preventScroll: true })
    }
  }, [intent, active])
  const refresh = () => update((value) => value + 1)
  const props = { snapshot, verify, revision, refresh, edit }
  function close(reload = false) {
    restore.current = intent?.source ?? null
    edit(undefined)
    if (reload) refresh()
  }
  return <div className="teams-workspace">
    <TeamDirectory {...props} active={active && !id} heading={heading} returned={lastOpened} />
    {selected && <TeamRoster {...props} active={active && id === selected} key={selected} id={selected} heading={heading} />}
    {active && intent && <TeamDialog intent={intent} snapshot={snapshot} verify={verify} reauthenticate={reauthenticate}
      change={change} close={close} complete={(teamId) => {
        if (!scope.current.active || scope.current.id !== id) return
        close(true)
        toast(notice[intent.kind])
        if (intent.kind === 'create') openCreated.current = teamId
      }} />}
  </div>
}

function TeamDirectory({ active, snapshot, verify, revision, refresh, edit, heading, returned }: TeamsDataProps & {
  heading: RefObject<HTMLHeadingElement | null>; returned?: string
}) {
  const { t, i18n } = useTranslation()
  const [menu, setMenu] = useState<string>()
  const pages = useTeamPages<TeamCursor>()
  const read = useCallback((signal: AbortSignal) => identity.teams(pages.search, pages.cursor, snapshot.csrf, signal),
    [pages.search, pages.cursor, snapshot.csrf])
  const { value, loading, failure } = useTeamRead(read, verify, revision + pages.revision, active)
  useLayoutEffect(() => {
    if (!active) setMenu(undefined)
    else (pages.scroll.current?.querySelector<HTMLElement>(`[data-return-target]`) ?? heading.current)?.focus({ preventScroll: true })
  }, [active, heading, pages.scroll])
  return <section className="teams-view" aria-label={t('teams')} hidden={!active}>
    <header className="teams-header">
      <h1 ref={active ? heading : undefined} tabIndex={-1}>{t('teams')}</h1>
      <Button className="button primary" leftSection={<Icon name="plus" />} onClick={(event) => edit({ kind: 'create', source: event.currentTarget })}>{t('createTeam')}</Button>
    </header>
    <div className="teams-toolbar"><TeamSearch label="searchTeams" pages={pages} />
      <TeamPaging label="teamPages" pages={pages} next={value?.next ?? null} loading={loading} beforePage={() => setMenu(undefined)} />
    </div>
    <div className="teams-table-scroll" ref={pages.scroll} role="region" aria-label={t('teamDirectory')} tabIndex={0} aria-busy={loading}>
      {value?.teams.length ? <table className="teams-table teams-directory">
        <thead><tr><th scope="col">{t('teamName')}</th><th scope="col">{t('teamState')}</th>
          <th className="teams-number" scope="col">{t('members')}</th><th scope="col"><span className="sr-only">{t('actionsColumn')}</span></th></tr></thead>
        <tbody>{value.teams.map((team) => <CommandRow key={team.id} opened={active && !loading && menu === team.id}
          setOpen={(open) => setMenu(open ? team.id : undefined)} disabled={loading} label={t('teamActions', { name: team.name })}
          items={(source) => <TeamMenuItems team={team} edit={edit} source={source} />}>
          <td><Link className="teams-record" to={`${teamsRoute}/${team.id}`} data-return-target={returned === team.id || undefined}>
            <bdi>{team.name}</bdi><small className="team-reference">{team.id.slice(0, 8)}</small></Link></td>
          <td><StateLabel active={team.active}>{t(team.active ? 'teamEnabled' : 'teamDisabled')}</StateLabel></td>
          <td className="teams-number">{new Intl.NumberFormat(i18n.language).format(team.member_count)}</td>
        </CommandRow>)}</tbody>
      </table> : <TeamReadState loading={loading} failure={failure} empty={pages.search ? 'noMatchingTeams' : 'noTeams'} retry={refresh} />}
    </div>
  </section>
}

function TeamRoster({ active, id, snapshot, verify, revision, refresh, edit, heading }: TeamsDataProps & { id: string; heading: RefObject<HTMLHeadingElement | null> }) {
  const { t, i18n } = useTranslation()
  const [historyOpen, setHistory] = useState(false)
  const [menu, setMenu] = useState<string>()
  const back = useRef<HTMLAnchorElement>(null)
  const detail = useCallback((signal: AbortSignal) => identity.team(id, signal), [id])
  const { value, loading, failure } = useTeamRead(detail, verify, revision, active)
  const team = value?.team
  const section = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    if (!active) setMenu(undefined)
    else (section.current?.querySelector('h1') ?? back.current)?.focus({ preventScroll: true })
  }, [active])
  return <section className="teams-view" ref={section} aria-label={t('teamDetails')} hidden={!active}>
    <div className="team-breadcrumb"><Link to={teamsRoute} ref={back}><Icon name="chevronLeft" />{t('backToTeams')}</Link></div>
    <header className="teams-header team-roster-header">
      <div className="team-heading-text">
        <h1 ref={active ? heading : undefined} tabIndex={-1}>{team ? <bdi>{team.name}</bdi> : t('teamDetails')}</h1>
        {team && <div className="team-summary">
          <StateLabel active={team.active}>{t(team.active ? 'teamEnabled' : 'teamDisabled')}</StateLabel>
          <span>{t('rosterCount', { count: team.member_count, total: new Intl.NumberFormat(i18n.language).format(team.member_count) })}</span>
        </div>}
      </div>
      {team && <TeamMenu label={t('teamActions', { name: team.name })} disabled={loading}
        opened={active && !loading && menu === 'team'} setOpen={(open) => setMenu(open ? 'team' : undefined)}
        items={(source) => <TeamMenuItems team={team} edit={edit} source={source} />} />}
    </header>
    {!team ? <TeamReadState loading={loading} failure={failure} empty="teamMissing" retry={refresh} /> : <>
      {!team.active && <div className="teams-disabled"><Callout kind="notice">{t('disabledRoster')}</Callout></div>}
      <div className="teams-roster-bar">
        <div className="teams-roster-label"><h2>{t('members')}</h2>{active && <Help label={t('teamMembershipHelpTitle')}>{t('teamMembershipHelp')}</Help>}</div>
        <div className="teams-roster-tools">
          <Button className="button secondary" aria-expanded={historyOpen} aria-controls="team-history" onClick={() => setHistory(!historyOpen)}>{t(historyOpen ? 'hideTeamHistory' : 'teamHistory')}</Button>
          <Button className="button primary" leftSection={<Icon name="plus" />} disabled={!team.active || loading}
            onClick={(event) => edit({ kind: 'add', team, source: event.currentTarget })}>{t('addMember')}</Button>
        </div>
      </div>
      <div className="team-history" id="team-history" role="region" aria-labelledby="team-history-title" tabIndex={0} hidden={!historyOpen}>
        <h3 id="team-history-title">{t('recentTeamChanges')}</h3>
        {value.audit.length ? <ul>{value.audit.map((event) => <li key={event.id}>
          <strong>{t(auditLabel[event.action]).replace(/\.$/, '')}{event.member && <>: <bdi>{event.member}</bdi></>}</strong>
          <span><bdi>{event.actor}</bdi> · <time dateTime={event.at}>{new Intl.DateTimeFormat(i18n.language, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(event.at))}</time></span>
        </li>)}</ul> : <p>{t('noTeamHistory')}</p>}
      </div>
    </>}
    <Members {...{ active, id, snapshot, verify, revision, refresh, edit, team }} allowed={!!team && !loading} />
  </section>
}

function Members({ active, id, snapshot, verify, revision, refresh, edit, team, allowed }: TeamsDataProps & { id: string; team?: Team; allowed: boolean }) {
  const { t } = useTranslation()
  const [menu, setMenu] = useState<string>()
  const pages = useTeamPages<string>()
  const read = useCallback((signal: AbortSignal) => identity.teamPeople(id, 'members', pages.search, pages.cursor, snapshot.csrf, signal),
    [id, pages.search, pages.cursor, snapshot.csrf])
  const { value, loading, failure } = useTeamRead(read, verify, revision + pages.revision, active && !!team)
  useLayoutEffect(() => { if (!active || !allowed) setMenu(undefined) }, [active, allowed])
  if (!team) return null
  return <>
    <div className="teams-toolbar"><TeamSearch label="searchMembers" pages={pages} />
      <TeamPaging label="memberPages" pages={pages} next={value?.next ?? null} loading={loading} beforePage={() => setMenu(undefined)} />
    </div>
    <div className="teams-table-scroll" ref={pages.scroll} role="region" aria-label={t('members')} tabIndex={0} aria-busy={loading}>
      {value?.people.length ? <table className="teams-table team-members">
        <thead><tr><th scope="col">{t('userColumn')}</th><th scope="col">{t('accountState')}</th><th scope="col"><span className="sr-only">{t('actionsColumn')}</span></th></tr></thead>
        <tbody>{value.people.map((person: Person) => <CommandRow key={person.id} opened={active && allowed && !loading && menu === person.id}
          setOpen={(open) => setMenu(open ? person.id : undefined)} disabled={!allowed || loading} label={t('userActions', { login: person.login })}
          items={(source) => <Menu.Item className="danger-command" onClick={() => source.current && edit({ kind: 'remove', team, person, source: source.current })}>{t('removeMember')}</Menu.Item>}>
          <td><PersonLabel person={person} /></td><td><StateLabel active={person.active}>{t(person.active ? 'accountActive' : 'accountDisabled')}</StateLabel></td>
        </CommandRow>)}</tbody>
      </table> : <TeamReadState loading={loading} failure={failure} empty={pages.search ? 'noMatchingMembers' : 'noMembers'} retry={refresh} />}
    </div>
  </>
}

type MenuProps = { opened: boolean; setOpen: (opened: boolean) => void; disabled: boolean; label: string; items: (source: RefObject<HTMLButtonElement | null>) => ReactNode }
function CommandRow({ children, ...props }: MenuProps & { children: ReactNode }) {
  const source = useRef<HTMLButtonElement>(null)
  function context(event: MouseEvent | KeyboardEvent) {
    if (props.disabled || event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return
    if ('key' in event && !(event.key === 'ContextMenu' || (event.shiftKey && event.key === 'F10'))) return
    const selection = window.getSelection()
    if ('button' in event && selection && !selection.isCollapsed && selection.containsNode(event.target as Node, true)) return
    event.preventDefault()
    if ('key' in event) event.stopPropagation()
    source.current?.focus({ preventScroll: true })
    props.setOpen(true)
  }
  return <tr onKeyDown={context} onContextMenu={context}>{children}<td><TeamMenu {...props} source={source} /></td></tr>
}

function TeamMenu({ label, opened, setOpen, disabled, items, source }: MenuProps & { source?: RefObject<HTMLButtonElement | null> }) {
  const own = useRef<HTMLButtonElement>(null)
  const trigger = source ?? own
  return <Menu opened={opened} onChange={setOpen} width="max-content" position="bottom-end" portalProps={overlayPortal} classNames={menuClasses}
    transitionProps={{ duration: 0 }} withInitialFocusPlaceholder={false} menuItemTabIndex={0} floatingStrategy="fixed" zIndex={500}>
    <Menu.Target><IconButton ref={trigger} icon="more" label={label} disabled={disabled} tooltipDisabled={opened} /></Menu.Target>
    <Menu.Dropdown>{items(trigger)}</Menu.Dropdown>
  </Menu>
}

function TeamMenuItems({ team, edit, source }: { team: Team; edit: TeamsDataProps['edit']; source: RefObject<HTMLButtonElement | null> }) {
  const { t } = useTranslation()
  const lifecycle = team.active ? 'disable' : 'enable'
  return <>
    <Menu.Item onClick={() => source.current && edit({ kind: 'rename', team, source: source.current })}>{t('renameTeam')}</Menu.Item>
    <Menu.Item className={team.active ? 'danger-command' : undefined} onClick={() => source.current && edit({ kind: lifecycle, team, source: source.current })}>
      {t(teamCommandLabel[lifecycle])}</Menu.Item>
  </>
}
