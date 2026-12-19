import { useEffect, useRef, useState } from 'react'
import { Button } from '@mantine/core'
import { Link } from 'react-router'
import { useTranslation } from 'react-i18next'
import { identity, IdentityError, type Pool, type PoolChange, type PoolCursor, type Snapshot } from '../identity/api'
import { useFeedback } from '../shared/overlays'
import { Callout, Icon } from '../shared/ui'
import { PoolDialog } from './PoolDialog'
import { RegistrySplit, type useRegistryDetails } from './RegistrySplit'
import './pools.css'

export const modelServicesRoute = '/admin/model-services'
type Page = Awaited<ReturnType<typeof identity.pools>>

export function PoolWorkspace({ active, snapshot, verify, reauthenticate, change, layout, onAddEndpoint }: {
  layout: ReturnType<typeof useRegistryDetails>;
  active: boolean; snapshot: Snapshot; verify: () => Promise<void>; reauthenticate: (password: string) => Promise<void>
  change: (change: PoolChange) => Promise<void>; onAddEndpoint: (pool: Pool) => void
}) {
  const { t, i18n } = useTranslation()
  const toast = useFeedback()
  const [history, setHistory] = useState<PoolCursor[]>([])
  const [revision, setRevision] = useState(0)
  const [page, setPage] = useState<Page>()
  const [loading, setLoading] = useState(true)
  const [failure, setFailure] = useState<'poolDenied' | 'poolReadFailed'>()
  const [intent, setIntent] = useState<{ pool?: Pool; source: HTMLElement }>()
  const [assignment, setAssignment] = useState<string>()
  const [endpointHistory, setEndpointHistory] = useState<string[]>([])
  const [assigned, setAssigned] = useState<Awaited<ReturnType<typeof identity.endpoints>>>()
  const [assignmentFailed, setAssignmentFailed] = useState(false)
  const assignedAfter = endpointHistory.at(-1) ?? ''
  useEffect(() => {
    if (!active || !assignment) return
    const controller = new AbortController()
    void identity.endpoints(assignedAfter, snapshot.csrf, controller.signal, { pool_id: assignment }).then((result) => {
      if (!controller.signal.aborted) setAssigned(result)
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return
      if (error instanceof IdentityError && (error.kind === 'denied' || error.kind === 'unauthenticated')) {
        setAssignment(undefined); void verify()
      } else setAssignmentFailed(true)
    })
    return () => controller.abort()
  }, [active, assignment, assignedAfter, snapshot.csrf, verify, revision])
  const detailTrigger = useRef<HTMLButtonElement>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const at = history.at(-1)
  const refresh = () => { setLoading(true); setAssigned(undefined); setAssignmentFailed(false); setRevision((value) => value + 1) }
  useEffect(() => {
    if (active) heading.current?.focus({ preventScroll: true })
  }, [active])
  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    setLoading(true)
    setFailure(undefined)
    void identity.pools(at, snapshot.csrf, controller.signal).then((value) => {
      if (controller.signal.aborted) return
      setPage(value)
      setLoading(false)
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return
      const denied = error instanceof IdentityError && (error.kind === 'denied' || error.kind === 'unauthenticated')
      setPage(undefined)
      if (denied) { setIntent(undefined); setAssignment(undefined); setAssigned(undefined); void verify() }
      setFailure(denied ? 'poolDenied' : 'poolReadFailed')
      setLoading(false)
    })
    return () => controller.abort()
  }, [active, at, revision, snapshot.csrf, verify])
  function close(reload: boolean) {
    const trigger = intent?.source
    setIntent(undefined)
    if (reload) refresh()
    requestAnimationFrame(() => {
      if (!heading.current?.offsetWidth) return
      if (!reload && trigger?.isConnected) trigger.focus({ preventScroll: true })
      else heading.current.focus({ preventScroll: true })
    })
  }
  const formatCap = new Intl.NumberFormat(i18n.language)
  const selected = page?.pools.find((pool) => pool.id === assignment)
  const setHasDetail = layout.setHasDetail
  useEffect(() => { setHasDetail(!!selected) }, [selected, setHasDetail])
  const detail = selected && <>
    <div className="pools-toolbar"><h3><bdi>{selected.name}</bdi></h3>
      {selected.enabled && <Button className="button secondary" disabled={loading} leftSection={<Icon name="plus" />}
        onClick={() => onAddEndpoint(selected)}>{t('poolAddEndpoint')}</Button>}
    </div>
    {selected.description && <p><bdi>{selected.description}</bdi></p>}
    <dl className="pool-settings"><div><dt>{t('poolCap')}</dt><dd>{formatCap.format(selected.concurrency_cap)}</dd></div>
      <div><dt>{t('poolState')}</dt><dd>{t(selected.enabled ? 'poolEnabled' : 'poolDisabled')}</dd></div></dl>
            <strong>{t('poolAssignedEndpoints')}</strong>
            <p>{t('poolAssignmentsHelp')}</p>
            {assignmentFailed ? <Callout>{t('endpointReadFailed')}</Callout> : assigned ? <>
              {assigned.endpoints.length ? <ul>{assigned.endpoints.map((endpoint) => <li key={endpoint.id}>
                <Link to={`/admin/model-services/endpoints?endpoint=${encodeURIComponent(endpoint.id)}`}><bdi>{endpoint.name}</bdi></Link>
              </li>)}</ul> : <p>{t('poolNoAssignments')}</p>}
              {(endpointHistory.length > 0 || assigned.next) && <div className="pools-controls">
                <Button className="button secondary" disabled={!endpointHistory.length}
                  onClick={() => { setEndpointHistory(endpointHistory.slice(0, -1)); setAssigned(undefined) }}>{t('previousPage')}</Button>
                <Button className="button secondary" disabled={!assigned.next}
                  onClick={() => { if (assigned.next) { setEndpointHistory([...endpointHistory, assigned.next]); setAssigned(undefined) } }}>{t('nextPage')}</Button>
              </div>}
            </> : <p role="status">{t('linksLoading')}</p>}
  </>
  const list = <section className="pools-view" aria-labelledby="pools-heading">
    <h1 id="pools-heading" ref={heading} tabIndex={-1}>{t('capacityPools')}</h1>
    <div className="pools-toolbar">
      <p>{t('poolsHelp')} <Link to="/admin/model-services/endpoints">{t('poolGoToEndpoints')}</Link></p>
      <Button className="button primary" leftSection={<Icon name="plus" />} disabled={loading || !!failure}
        onClick={(event) => setIntent({ source: event.currentTarget })}>{t('createPool')}</Button>
    </div>
    <div aria-busy={loading}>
      {loading && <p role="status">{t('linksLoading')}</p>}
      {failure && <Callout>{t(failure)}</Callout>}
      {!loading && !failure && page?.pools.length === 0 && <p role="status">{t(at ? 'noPoolsPage' : 'noPools')}</p>}
      {!!page?.pools.length && <ul className="pools-list" aria-label={t('capacityPools')}>
        {page.pools.map((pool) => <li key={pool.id} className="pool-row">
          <div className="pool-summary"><strong><bdi>{pool.name}</bdi></strong>
            {pool.description && <span><bdi>{pool.description}</bdi></span>}</div>
          <dl className="pool-settings"><div><dt>{t('poolCap')}</dt><dd>{formatCap.format(pool.concurrency_cap)}</dd></div>
            <div><dt>{t('poolState')}</dt><dd data-enabled={pool.enabled}>{t(pool.enabled ? 'poolEnabled' : 'poolDisabled')}</dd></div>
            <div><dt>{t('poolAssignedEndpoints')}</dt><dd>{formatCap.format(pool.endpoint_count)}</dd></div></dl>
          <div className="registry-row-actions">
            <Button className="button secondary" disabled={loading} aria-label={t('poolViewNamed', { name: pool.name })}
              aria-expanded={layout.open && assignment === pool.id} aria-controls={assignment === pool.id ? 'pool-assignments' : undefined}
              onClick={(event) => {
                detailTrigger.current = event.currentTarget
                if (assignment !== pool.id) { setAssignment(pool.id); setEndpointHistory([]); setAssigned(undefined); setAssignmentFailed(false) }
                layout.show()
                requestAnimationFrame(() => document.getElementById('pool-assignments')?.focus())
              }}
            >{t('registryDetails')}</Button>
          <Button className="button secondary" aria-label={t('editNamedPool', { name: pool.name })} disabled={loading}
            onClick={(event) => setIntent({ pool, source: event.currentTarget })}>{t('editPool')}</Button>
          </div>

        </li>)}
      </ul>}
    </div>
    {failure !== 'poolDenied' && <nav aria-label={t('poolListControls')} className="pools-controls">
      <Button className="button secondary" disabled={loading} onClick={refresh}>{t('refreshLinks')}</Button>
      {(!!history.length || page?.next) && <>
        <Button className="button secondary" disabled={loading || !history.length} onClick={() => {
          setLoading(true); setHistory((value) => value.slice(0, -1))
        }}>{t('previousPage')}</Button>
        <Button className="button secondary" disabled={loading || !page?.next} onClick={() => {
          if (page?.next) { setLoading(true); setHistory([...history, page.next]) }
        }}>{t('nextPage')}</Button>
      </>}
    </nav>}
    {active && intent && <PoolDialog pool={intent.pool} fresh={snapshot.fresh} change={change} reauthenticate={reauthenticate}
      close={close} complete={() => {
        toast(intent.pool ? 'poolSaved' : 'poolCreated')
        // A newly created name may sort onto another page. Start at the first page after creation.
        if (!intent.pool) setHistory([])
        close(true)
      }} />}
  </section>
  return <RegistrySplit id="pool-assignments" primary={list} detail={detail} layout={layout}
    name={selected && t('poolViewNamed', { name: selected.name })} onClose={() => {
      layout.hide()
      requestAnimationFrame(() => (detailTrigger.current?.isConnected ? detailTrigger.current : heading.current)?.focus())
    }} />
}
