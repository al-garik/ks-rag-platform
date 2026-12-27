import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { Button } from '@mantine/core'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router'
import { useTranslation } from 'react-i18next'
import { identity, IdentityError, type Endpoint, type EndpointChange, type ModelConfigChange, type Snapshot } from '../identity/api'
import { DataSurface, ListMessage, PageHeading, RecordLabel, StatusBadge } from '../shared/composition'
import { useFeedback } from '../shared/overlays'
import { Callout, Icon } from '../shared/ui'
import { EndpointDialog } from './EndpointDialog'
import { EndpointModels } from './EndpointModels'
import './pools.css'
import './endpoints.css'

export const endpointsRoute = '/admin/model-services/endpoints'
const connectionHref = (id: string) => `${endpointsRoute}?endpoint=${encodeURIComponent(id)}`
type Page = Awaited<ReturnType<typeof identity.endpoints>>
type Scope = { value: Page; id: string } | { id: string; failure: true }

export function EndpointWorkspace({ active, snapshot, verify, reauthenticate, change, addFor, consumeAddFor, modelChange }: {
  active: boolean; snapshot: Snapshot; verify: () => Promise<void>; reauthenticate: (password: string) => Promise<void>
  change: (change: EndpointChange) => Promise<string>; addFor?: NonNullable<Endpoint['pool']>; consumeAddFor: () => void; modelChange: (command: ModelConfigChange) => Promise<string>
}) {
  const { t, i18n } = useTranslation()
  const toast = useFeedback()
  const [params] = useSearchParams()
  const { state: locationState } = useLocation()
  const navigate = useNavigate()
  const requested = active ? params.get('endpoint') : null
  const focusId = requested && /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(requested) ? requested : null
  const [history, setHistory] = useState<string[]>([])
  const [revision, setRevision] = useState(0)
  const [page, setPage] = useState<Page>()
  const [scope, setScope] = useState<Scope>()
  const [loading, setLoading] = useState(true)
  const [failure, setFailure] = useState<'endpointDenied' | 'endpointReadFailed'>()
  const [intent, setIntent] = useState<{ endpoint?: Endpoint; initialPool?: NonNullable<Endpoint['pool']>; source: HTMLElement }>()
  const accessReads = useRef(new AbortController())
  const denied = useCallback(() => {
    accessReads.current.abort()
    accessReads.current = new AbortController()
    setPage(undefined); setScope(undefined); setIntent(undefined); setLoading(false); setFailure('endpointDenied'); void verify()
  }, [verify])
  const listHeading = useRef<HTMLHeadingElement>(null)
  const detailHeading = useRef<HTMLHeadingElement>(null)
  const directory = useRef<HTMLDivElement>(null)
  const details = useRef<HTMLDivElement>(null)
  const previous = useRef<string | null>(null)
  const after = history.at(-1) ?? ''
  const selectedScope = scope?.id === focusId ? scope : undefined
  const detailPage = selectedScope && 'value' in selectedScope ? selectedScope.value : undefined
  const selected = detailPage?.endpoints.find(({ id }) => id === focusId)
  const title = selected?.name ?? (!failure && !selectedScope ? page?.endpoints.find(({ id }) => id === focusId)?.name : undefined)
  const refresh = () => { setLoading(true); setRevision(value => value + 1) }
  useLayoutEffect(() => {
    if (!active) { setIntent(undefined); previous.current = null; return }
    if (focusId) {
      if (details.current) details.current.scrollTop = 0
      detailHeading.current?.focus({ preventScroll: true })
    } else {
      const href = previous.current && connectionHref(previous.current)
      const target = href && [...(directory.current?.querySelectorAll<HTMLAnchorElement>('.connection-link') ?? [])]
        .find(link => link.getAttribute('href') === href)
      ;(target || listHeading.current)?.focus({ preventScroll: true })
    }
    previous.current = focusId
  }, [active, focusId])
  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    const signal = AbortSignal.any([controller.signal, accessReads.current.signal])
    setLoading(true); setFailure(undefined)
    void identity.endpoints(focusId ? '' : after, snapshot.csrf, signal, focusId ? { endpoint_id: focusId } : undefined).then(value => {
      if (signal.aborted) return
      if (focusId) setScope({ id: focusId, value }); else setPage(value)
      setLoading(false)
    }).catch((error: unknown) => {
      if (signal.aborted) return
      if (error instanceof IdentityError && (error.kind === 'denied' || error.kind === 'unauthenticated')) { denied(); return }
      if (focusId) setScope({ id: focusId, failure: true }); else setPage(undefined)
      setFailure('endpointReadFailed'); setLoading(false)
    })
    return () => controller.abort()
  }, [active, after, revision, snapshot.csrf, denied, focusId])
  useEffect(() => {
    if (!active || !addFor || !page || loading || failure || !listHeading.current) return
    setIntent({ initialPool: addFor, source: listHeading.current })
    consumeAddFor()
  }, [active, addFor, page, loading, failure, consumeAddFor])
  function close(reload: boolean) {
    const trigger = intent?.source
    setIntent(undefined)
    if (reload) refresh()
    requestAnimationFrame(() => {
      if (!reload && trigger?.isConnected && trigger.getClientRects().length) trigger.focus({ preventScroll: true })
      else (focusId ? detailHeading : listHeading).current?.focus({ preventScroll: true })
    })
  }
  const number = new Intl.NumberFormat(i18n.language)
  const credentialStatus = (endpoint: Endpoint) => t(endpoint.auth === 'none' ? 'endpointNoCredentialRequired' : endpoint.credential_configured ? 'endpointStored' : 'endpointMissingCredential')
  const location = (endpoint: Endpoint) => t(endpoint.trust === 'local' ? 'endpointLocal' : 'endpointExternal')
  const poolName = (endpoint: Endpoint) => endpoint.pool ? <><bdi>{endpoint.pool.name}</bdi>{!endpoint.pool.enabled && ` · ${t('poolDisabled')}`}</> : t('endpointNoPool')
  const status = (endpoint: Endpoint) => <StatusBadge tone={endpoint.auth !== 'none' && !endpoint.credential_configured ? 'attention' : 'neutral'}>{credentialStatus(endpoint)}</StatusBadge>
  const footer = failure !== 'endpointDenied' && <>
    <Button className="button secondary" disabled={loading} onClick={refresh}>{t('refreshLinks')}</Button>
    {(!!history.length || page?.next) && <div className="paging-actions">
      <Button className="button secondary" disabled={loading || !history.length} onClick={() => {
        setLoading(true); setHistory(value => value.slice(0, -1))
      }}>{t('previousPage')}</Button>
      <Button className="button secondary" disabled={loading || !page?.next} onClick={() => {
        if (page?.next) { setLoading(true); setHistory([...history, page.next]) }
      }}>{t('nextPage')}</Button>
    </div>}
  </>
  const problem = failure && <ListMessage status={false}><Callout>{t(failure)}</Callout></ListMessage>
  const list = <div ref={directory} className="admin-workspace" hidden={!!focusId}><div className="admin-inset"><div className="admin-page">
    <PageHeading title={t('modelServices')} description={t('serviceConnectionsHelp')} icon="server" headingRef={listHeading}
      actions={<Button className="button primary" leftSection={<Icon name="plus" />} disabled={loading || !!failure || !page}
        onClick={event => setIntent({ source: event.currentTarget })}>{t('addConnection')}</Button>} />
    <DataSurface title={t('serviceConnections')} description={t('serviceListHelp')} footer={footer}>
      <div aria-busy={loading}>
        {loading && !page ? <ListMessage>{t('linksLoading')}</ListMessage> : problem || (page?.endpoints.length ? <ul className="connections-list">
          {page.endpoints.map(endpoint => <li key={endpoint.id}>
            <Link to={connectionHref(endpoint.id)} className="record-link connection-link" state={{ fromConnections: true }}
              aria-label={endpoint.name} aria-describedby={`connection-meta-${endpoint.id}`}>
              <RecordLabel title={endpoint.name} detail={endpoint.base_url} emblem={<span className="record-emblem"><Icon name="server" /></span>} />
              <span className="connection-meta" id={`connection-meta-${endpoint.id}`}>
                <span>{location(endpoint)}</span>{status(endpoint)}
              </span>
              <span className="connection-indicator"><Icon name="chevronRight" /></span>
            </Link>
          </li>)}
        </ul> : page && <ListMessage>{t(after ? 'noEndpointsPage' : 'noEndpoints')}</ListMessage>)}
      </div>
    </DataSurface>
  </div></div></div>
  return <>
    {list}
    {!!focusId && <div ref={details} className="admin-workspace"><div className="admin-inset"><div className="admin-page">
      <Link to={endpointsRoute} className="connection-back" onClick={event => {
        if (locationState?.fromConnections === true && !event.metaKey && !event.ctrlKey && !event.altKey && !event.shiftKey && event.button === 0) {
          event.preventDefault(); void navigate(-1)
        }
      }} replace><Icon name="chevronLeft" />{t('backToConnections')}</Link>
      <PageHeading title={title ? <bdi>{title}</bdi> : t('serviceConnection')} description={selected && <bdi>{selected.base_url}</bdi>}
        icon="server" headingRef={detailHeading} actions={selected && <Button className="button secondary" disabled={loading}
          onClick={event => setIntent({ endpoint: selected, source: event.currentTarget })}>{t('editConnection')}</Button>} />
      {problem || (!selected ? <DataSurface title={t('connectionSettings')}><ListMessage>{t(loading || !selectedScope ? 'linksLoading' : 'endpointMissing')}</ListMessage></DataSurface> :
        <div className="connection-overview">
          <EndpointModels key={`${selected.id}:${selected.version}`} endpoint={selected} active={active} loading={loading}
            snapshot={snapshot} onDenied={denied} change={modelChange} />
          <DataSurface title={t('connectionSettings')}>
            <div className="connection-settings">
              <dl className="connection-properties">
                <div><dt>{t('serviceLocation')}</dt><dd>{location(selected)}</dd></div>
                <div><dt>{t('endpointCredential')}</dt><dd>{status(selected)}</dd></div>
                <div><dt>{t('poolCap')}</dt><dd>{number.format(selected.concurrency_cap)}</dd></div>
                <div><dt>{t('endpointPool')}</dt><dd>{poolName(selected)}</dd></div>
              </dl>
              {selected.trust === 'local' && selected.auth !== 'none' && selected.base_url.startsWith('http://') && <Callout kind="warning">{t('endpointKeyPlaintext')}</Callout>}
              {selected.pool?.enabled === false && <Callout kind="warning">{t('endpointPoolUnavailable')}</Callout>}
              <details className="registry-technical"><summary>{t('connectionMore')}</summary>
                <dl className="connection-properties">
                  <div><dt>{t('endpointAuth')}</dt><dd>{t(selected.auth === 'none' ? 'endpointKeyless' : selected.auth === 'bearer' ? 'endpointBearer' : 'endpointAnthropic')}</dd></div>
                  <div><dt>{t('endpointQueue')}</dt><dd>{number.format(selected.queue_ms)}</dd></div>
                  <div><dt>{t('endpointTransport')}</dt><dd>{number.format(selected.transport_ms)}</dd></div>
                  <div><dt>{t('endpointRate')}</dt><dd>{selected.rate_per_minute === null ? t('endpointRateUnset') : number.format(selected.rate_per_minute)}</dd></div>
                  <div><dt>{t('endpointRetries')}</dt><dd>{number.format(selected.retries)}</dd></div>
                  <div><dt>{t('endpointId')}</dt><dd><code>{selected.id}</code></dd></div>
                  <div><dt>{t('endpointRevision')}</dt><dd>{selected.version}</dd></div>
                </dl>
              </details>
            </div>
          </DataSurface>
        </div>)}
      {failure === 'endpointReadFailed' && <Button className="button secondary connection-retry" onClick={refresh}>{t('retry')}</Button>}
    </div></div></div>}
    {active && intent && (focusId ? detailPage : page) && <EndpointDialog endpoint={intent.endpoint} initialPool={intent.initialPool}
      credentialStorageAvailable={(focusId ? detailPage : page)!.credentialStorageAvailable} snapshot={snapshot} verify={verify}
      change={change} reauthenticate={reauthenticate} close={close} complete={id => {
        toast(intent.endpoint ? 'endpointSaved' : 'endpointCreated')
        if (intent.endpoint) close(true)
        else {
          setIntent(undefined); setLoading(true)
          void navigate(connectionHref(id), { state: { fromConnections: true } })
        }
      }} />}
  </>
}
