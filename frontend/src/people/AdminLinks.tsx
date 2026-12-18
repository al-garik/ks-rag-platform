import { useCallback, useEffect, useRef, useState, type KeyboardEvent, type MouseEvent } from 'react'
import { Button, Menu } from '@mantine/core'
import { NavLink } from 'react-router'
import { useTranslation } from 'react-i18next'
import { identity, linkStates, type LinkKind, type LinkRecord, type LinkState } from '../identity/api'
import { WorkbenchSelect } from '../shared/controls'
import { IconButton, menuClasses, overlayPortal, useFeedback, WorkbenchDialog } from '../shared/overlays'
import { Callout, Icon } from '../shared/ui'
import { LinkDialog, type LinkIntent } from './LinkDialog'
import { LinkTime, useLinkRead, type LinkProps } from './link-read'
import { clearLinkReference, readLinkReference } from './link-reference'
import './links.css'

export const invitationsRoute = '/admin/invitations'
export const stateLabel = { pending: 'linkPending', accepted: 'linkAccepted', expired: 'linkExpired', revoked: 'linkRevoked' } as const
const auditLabel = { 'invite-issue': 'inviteIssued', 'invite-revoke': 'linkRevoked', 'invite-redeem': 'linkAccepted',
  'recovery-issue': 'resetIssued', 'recovery-revoke': 'linkRevoked', 'recovery-redeem': 'resetCompleted' } as const
export function AdminLinks({ active, kind, ...props }: LinkProps & { active: boolean; kind: LinkKind }) {
  const { t } = useTranslation()
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => { if (active) heading.current?.focus({ preventScroll: true }) }, [active, kind])
  return <section className="links-view" aria-labelledby="links-heading">
    <h1 id="links-heading" ref={heading} tabIndex={-1}>{t('invitations')}</h1>
    <nav className="links-sections" aria-label={t('invitations')}>
      <NavLink end to={invitationsRoute}>{t('inviteLinks')}</NavLink>
      <NavLink to={`${invitationsRoute}/recovery`}>{t('accountRecovery')}</NavLink>
    </nav>
    <Ledger {...props} kind="invitations" active={active && kind === 'invitations'} />
    <Ledger {...props} kind="recovery" active={active && kind === 'recovery'} />
  </section>
}

function Ledger({ kind, active, snapshot, verify, ...props }: LinkProps & { kind: LinkKind; active: boolean }) {
  const { t } = useTranslation()
  const toast = useFeedback()
  const recovery = kind === 'recovery'
  const [state, setState] = useState<LinkState | ''>('')
  const [pages, setPages] = useState<string[]>([])
  const [revision, setRevision] = useState(0)
  const [intent, setIntent] = useState<LinkIntent>()
  const [history, setHistory] = useState<LinkRecord>()
  const [menu, setMenu] = useState<string>()
  const refreshButton = useRef<HTMLButtonElement>(null)
  const returnTo = useRef<HTMLButtonElement | null>(null)
  function restoreFocus() {
    const trigger = returnTo.current
    returnTo.current = null
    requestAnimationFrame(() => {
      if (trigger?.isConnected && !trigger.disabled) trigger.focus({ preventScroll: true })
      else refreshButton.current?.focus({ preventScroll: true })
    })
  }
  const actor = snapshot.account.id
  const [reference, setReference] = useState(() => readLinkReference(actor, kind))
  const [revokeReference, setRevokeReference] = useState<string>()
  const [confirmDismiss, setConfirmDismiss] = useState(false)
  const refresh = (first = false) => { if (first) setPages([]); setRevision((n) => n + 1) }
  const after = pages.at(-1) ?? ''
  const load = useCallback((signal: AbortSignal) => {
    void revision // explicit refresh even when the query parameters have not changed
    return identity.links(kind, state, after, snapshot.csrf, signal)
  }, [kind, state, after, snapshot.csrf, revision])
  const result = useLinkRead(load, verify, active)
  const checkReference = useCallback((signal: AbortSignal) => {
    void revision
    return identity.linkStatus(kind, reference!, snapshot.csrf, signal)
  }, [kind, reference, snapshot.csrf, revision])
  const reconciled = useLinkRead(checkReference, verify, active && !!reference)
  useEffect(() => {
    if (!active) { setMenu(undefined); setIntent(undefined); setHistory(undefined); refresh() }
  }, [active])
  return <div hidden={!active} className="link-ledger">
    <div className="links-lead">
      <p>{t(recovery ? 'recoveryLedgerHelp' : 'inviteLedgerHelp')}</p>
      <Button className="button primary" leftSection={<Icon name="plus" />} disabled={!!reference} onClick={(event) => { returnTo.current = event.currentTarget; setIntent({ action: 'issue' }) }}>
        {t(recovery ? 'issueReset' : 'issueInvite')}
      </Button>
    </div>
    <div className="links-toolbar">
      <WorkbenchSelect aria-label={t('linkStatus')} value={state || 'all'} data={[{ value: 'all', label: t('allLinkStates') },
        ...linkStates.map((value) => ({ value, label: t(recovery && value === 'accepted' ? 'resetCompleted' : stateLabel[value]) }))]}
        onChange={(value) => { setPages([]); setState(value === 'all' ? '' : value as LinkState) }} />
      <Button className="button secondary" ref={refreshButton} onClick={() => refresh()}>{t('refreshLinks')}</Button>
      {(pages.length > 0 || result?.value?.next) && <nav aria-label={t('linkPages')} className="links-pages">
        <Button className="button secondary" disabled={!pages.length || !result} onClick={() => setPages(pages.slice(0, -1))}>{t('previousPage')}</Button>
        <Button className="button secondary" disabled={!result?.value?.next} onClick={() => {
          if (result?.value?.next) setPages([...pages, result.value.next])
        }}>{t('nextPage')}</Button>
      </nav>}
    </div>
    {reference && <aside className="link-reconciliation" aria-label={t('linkReconcileTitle')}>
      <strong>{t('linkReconcileTitle')}</strong> <code>{reference}</code>
      <p>{t(reconciled?.failure ? reconciled.failure : !reconciled ? 'linksLoading' : reconciled.value ? 'linkReconcileFound' : 'linkReconcileMissing')}</p>
      {reconciled?.value && <div className="link-actions">
        <bdi>{reconciled.value.login ?? t('inviteAnyLogin')}</bdi>
        <span className="link-state">{t(recovery && reconciled.value.state === 'accepted' ? 'resetCompleted' : stateLabel[reconciled.value.state])}</span>
        <Button className="button secondary" onClick={(event) => { returnTo.current = event.currentTarget; if (reconciled.value) setHistory(reconciled.value) }}>{t('linkHistory')}</Button>
        {reconciled.value.state === 'pending' && <Button className="button secondary"
          onClick={(event) => { returnTo.current = event.currentTarget; if (reconciled.value) setIntent({ action: 'revoke', row: reconciled.value }) }}>{t('revokeLink')}</Button>}
      </div>}
      {confirmDismiss ? <div className="link-actions">
        <p>{t('linkDismissHelp')}</p>
        <Button className="button secondary" onClick={() => setConfirmDismiss(false)}>{t('cancel')}</Button>
        <Button className="button secondary" onClick={() => { clearLinkReference(actor, kind); setReference(undefined); setConfirmDismiss(false) }}>{t('linkDismiss')}</Button>
      </div> : <Button className="button secondary" onClick={() => setConfirmDismiss(true)}>{t('linkDismiss')}</Button>}
    </aside>}
    {revokeReference && <Callout kind="notice">{t('linkReconcileRef')} <code>{revokeReference}</code></Callout>}
    {!result && <p role="status">{t('linksLoading')}</p>}
    {result?.failure && <Callout>{t(result.failure)}</Callout>}
    {result?.value && !result.value.links.length && <p className="links-empty">{t(state ? 'noLinksState' : recovery ? 'noResetLinks' : 'noInviteLinks')}</p>}
    {!!result?.value?.links.length && <ul className="link-records" aria-label={t(recovery ? 'accountRecovery' : 'inviteLinks')}>
      {result.value.links.map((row) => <LinkRow key={row.id} row={row} recovery={recovery} opened={active && menu === row.id}
        setOpen={(opened) => setMenu(opened ? row.id : undefined)} openHistory={(source) => {
          returnTo.current = source; setHistory(row)
        }} revoke={(source) => { returnTo.current = source; setIntent({ action: 'revoke', row }) }} />)}
    </ul>}
    {active && intent && <LinkDialog {...props} kind={kind} snapshot={snapshot} verify={verify} intent={intent}
      close={(id) => {
        setIntent(undefined)
        restoreFocus()
        if (intent.action === 'issue') setReference(readLinkReference(actor, kind))
        else if (id) setRevokeReference(id)
        if (id) { setState(''); refresh(true) }
      }}
      committed={() => {
        if (intent.action === 'revoke' && intent.row.id === reference) { clearLinkReference(actor, kind); setReference(undefined); setConfirmDismiss(false) }
        setRevokeReference(undefined); if (intent.action === 'issue') setState(''); refresh(intent.action === 'issue');
        toast(intent.action === 'revoke' ? 'linkRevokedNotice' : recovery ? 'resetIssued' : 'inviteIssued') }} />}
    {active && history && <History kind={kind} row={history} snapshot={snapshot} verify={verify} close={() => { setHistory(undefined); restoreFocus() }} />}
  </div>
}

function LinkRow({ row, recovery, opened, setOpen, openHistory, revoke }: {
  row: LinkRecord; recovery: boolean; opened: boolean; setOpen: (opened: boolean) => void
  openHistory: (source: HTMLButtonElement | null) => void; revoke: (source: HTMLButtonElement | null) => void
}) {
  const { t } = useTranslation()
  const source = useRef<HTMLButtonElement>(null)
  function context(event: MouseEvent | KeyboardEvent) {
    if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return
    if ('key' in event && !(event.key === 'ContextMenu' || (event.shiftKey && event.key === 'F10'))) return
    const selection = window.getSelection()
    if ('button' in event && selection && !selection.isCollapsed && selection.containsNode(event.target as Node, true)) return
    event.preventDefault()
    if ('key' in event) event.stopPropagation()
    source.current?.focus({ preventScroll: true })
    setOpen(true)
  }
  return <li className="link-record" onContextMenu={context} onKeyDown={context}>
    <div className="link-assignment">
      <strong><bdi>{row.login ?? t('inviteAnyLogin')}</bdi></strong>
      {!recovery && <span>{t(row.role === 'admin' ? 'linkAdminRole' : 'linkUserRole')}{' · '}<bdi>{row.team ?? t('inviteNoTeam')}</bdi>{row.team_id && <> <code title={row.team_id}>{row.team_id.slice(0, 8)}</code></>}</span>}
      <span>{t('linkRef')} <code title={row.id}>{row.id.slice(0, 8)}</code></span>
    </div>
    <div className="link-dates">
      <span>{t('issuedBy')} <bdi>{row.issuer}</bdi> · <LinkTime value={row.issued_at} /></span>
      <span>{t(row.state === 'pending' ? 'linkDeadline' : 'linkOriginalExpiry')} <LinkTime value={row.expires_at} /></span>
    </div>
    <div className="link-actions">
      <span className="link-state" data-state={row.state}>{t(recovery && row.state === 'accepted' ? 'resetCompleted' : stateLabel[row.state])}</span>
      <Menu opened={opened} onChange={setOpen} width="max-content" position="bottom-end" portalProps={overlayPortal} classNames={menuClasses}
        transitionProps={{ duration: 0 }} withInitialFocusPlaceholder={false} menuItemTabIndex={0} floatingStrategy="fixed" zIndex={500}>
        <Menu.Target><IconButton ref={source} icon="more" label={t('linkRowActions', { ref: row.id.slice(0, 8) })} tooltipDisabled={opened} /></Menu.Target>
        <Menu.Dropdown>
          <Menu.Item onClick={() => openHistory(source.current)}>{t('linkHistory')}</Menu.Item>
          {row.state === 'pending' && <Menu.Item className="danger-command" onClick={() => revoke(source.current)}>{t('revokeLink')}</Menu.Item>}
        </Menu.Dropdown>
      </Menu>
    </div>
  </li>
}

function History({ kind, row, snapshot, verify, close }: Pick<LinkProps, 'snapshot' | 'verify'> & { kind: LinkKind; row: LinkRecord; close: () => void }) {
  const { t } = useTranslation()
  const [revision, setRevision] = useState(0)
  const read = useCallback((signal: AbortSignal) => {
    void revision
    return identity.linkHistory(kind, row.id, snapshot.csrf, signal)
  }, [kind, row.id, snapshot.csrf, revision])
  const result = useLinkRead(read, verify)
  return <WorkbenchDialog opened returnFocus={false} onClose={close} title={t('linkHistory')}>
    <p className="link-dialog-text"><strong><bdi>{row.login ?? t('inviteAnyLogin')}</bdi></strong>{' · '}<code>{row.id}</code></p>
    <p className="link-dialog-text">{t('linkHistoryHelp')}</p>
    {!result && <p role="status">{t('linksLoading')}</p>}
    {result?.failure && <><Callout>{t(result.failure)}</Callout><Button className="button secondary" onClick={() => setRevision(revision + 1)}>{t('retry')}</Button></>}
    {result?.value && !result.value.length && <p>{t('noLinkHistory')}</p>}
    <ul className="link-events">{result?.value?.map((event, index) => <li key={index}>
      <strong>{t(auditLabel[event.action])}</strong> · <LinkTime value={event.at} />
      <div>{t('linkActor')} <bdi>{event.actor ?? t('linkHolder')}</bdi>
        {event.target && <> · {t('linkTarget')} <bdi>{event.target}</bdi></>}
      </div>
      {event.role && <div>{t(event.role === 'admin' ? 'linkAdminRole' : 'linkUserRole')} · <bdi>{event.team ?? t('inviteNoTeam')}</bdi>{event.team_id && <> <code title={event.team_id}>{event.team_id.slice(0, 8)}</code></>} · <bdi>{event.login ?? t('inviteAnyLogin')}</bdi></div>}
    </li>)}</ul>
  </WorkbenchDialog>
}
