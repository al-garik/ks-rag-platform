import { useCallback, useEffect, useRef, useState } from 'react'
import { Button } from '@mantine/core'
import { useSearchParams, Link } from 'react-router'
import { useTranslation } from 'react-i18next'
import { identity, IdentityError, type Endpoint, type EndpointChange, type Snapshot } from '../identity/api'
import { useFeedback } from '../shared/overlays'
import { Callout, Icon } from '../shared/ui'
import { EndpointDialog } from './EndpointDialog'
import { Verification } from './Verification'
import { RegistrySplit, type useRegistryDetails } from './RegistrySplit'
import './pools.css'
import './endpoints.css'

export const endpointsRoute = '/admin/model-services/endpoints'
type Page = Awaited<ReturnType<typeof identity.endpoints>>

export function EndpointWorkspace({ active, snapshot, verify, reauthenticate, change, layout, addFor, consumeAddFor, onAddModel }: {
  layout: ReturnType<typeof useRegistryDetails>;
  active: boolean; snapshot: Snapshot; verify: () => Promise<void>; reauthenticate: (password: string) => Promise<void>
  change: (change: EndpointChange) => Promise<string>; addFor?: NonNullable<Endpoint['pool']>; consumeAddFor: () => void; onAddModel: (endpoint: Endpoint) => void
}) {
  const { t, i18n } = useTranslation()
  const toast = useFeedback()
  const [params, setParams] = useSearchParams()
  const requested = active ? params.get('endpoint') : null
  const focusId = requested && /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(requested) ? requested : null
  const [selection, select] = useState<string>()
  const [history, setHistory] = useState<string[]>([])
  const [revision, setRevision] = useState(0)
  const [page, setPage] = useState<Page>()
  const [loading, setLoading] = useState(true)
  const [failure, setFailure] = useState<'endpointDenied' | 'endpointReadFailed'>()
  const [intent, setIntent] = useState<{ endpoint?: Endpoint; initialPool?: NonNullable<Endpoint['pool']>; source: HTMLElement }>()
  const accessReads = useRef(new AbortController())
  const denied = useCallback(() => {
    accessReads.current.abort()
    accessReads.current = new AbortController()
    setPage(undefined); setIntent(undefined); select(undefined); setLoading(false); setFailure('endpointDenied'); void verify()
  }, [verify])
  const selectedDetailsButton = useRef<HTMLButtonElement>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (!active || !focusId) return
    layout.show()
    // Reopen on navigation to a linked endpoint, not on preference updates.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, focusId])
  const after = focusId ? '' : history.at(-1) ?? ''
  const refresh = () => { setLoading(true); setRevision((value) => value + 1) }
  useEffect(() => { if (active) heading.current?.focus({ preventScroll: true }) }, [active])
  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    const signal = AbortSignal.any([controller.signal, accessReads.current.signal])
    setLoading(true)
    setFailure(undefined)
    void identity.endpoints(after, snapshot.csrf, signal, focusId ? { endpoint_id: focusId } : undefined).then((value) => {
      if (signal.aborted) return
      setPage(value)
      setLoading(false)
    }).catch((error: unknown) => {
      if (signal.aborted) return
      setPage(undefined)
      if (error instanceof IdentityError && (error.kind === 'denied' || error.kind === 'unauthenticated')) denied()
      else setFailure('endpointReadFailed')
      setLoading(false)
    })
    return () => controller.abort()
  }, [active, after, revision, snapshot.csrf, denied, focusId])
  useEffect(() => {
    if (!active || !addFor || !page || loading || failure || !heading.current) return
    setIntent({ initialPool: addFor, source: heading.current })
    consumeAddFor()
  }, [active, addFor, page, loading, failure, consumeAddFor])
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
  const number = new Intl.NumberFormat(i18n.language)
  const selected = page?.endpoints.find((endpoint) => endpoint.id === (focusId ?? selection))
  useEffect(() => {
    if (active && !loading && focusId && selected) {
      select(selected.id)
      document.getElementById('endpoint-inspector')?.focus({ preventScroll: true })
    }
  }, [active, loading, focusId, selected])
  const setHasDetail = layout.setHasDetail
  useEffect(() => { setHasDetail(!!selected) }, [selected, setHasDetail])
  const credentialStatus = (endpoint: Endpoint) => t(endpoint.auth === 'none' ? 'endpointNoCredentialRequired' : endpoint.credential_configured ? 'endpointStored' : 'endpointMissingCredential')
  const poolName = (endpoint: Endpoint) => endpoint.pool ? <><bdi>{endpoint.pool.name}</bdi>{!endpoint.pool.enabled && ` · ${t('poolDisabled')}`}</> : t('endpointNoPool')
  const detail = selected && <>
    <div className="pools-toolbar"><h3><bdi>{selected.name}</bdi></h3>
      <Button className="button secondary" leftSection={<Icon name="plus" />} disabled={loading || selected.pool?.enabled === false}
        onClick={() => onAddModel(selected)}>{t('modelCreate')}</Button></div>
    <Verification key={`${selected.id}:${selected.version}`} selection={{ endpoint_id: selected.id, endpoint_version: selected.version }}
      active={active && layout.open && !loading} csrf={snapshot.csrf} onDenied={denied} />
    <dl className="pool-settings">
      <div><dt>{t('endpointBase')}</dt><dd><bdi>{selected.base_url}</bdi></dd></div>
      <div><dt>{t('endpointTrust')}</dt><dd>{t(selected.trust === 'local' ? 'endpointLocal' : 'endpointExternal')}</dd></div>
      <div><dt>{t('endpointCredential')}</dt><dd>{credentialStatus(selected)}</dd></div>
      <div><dt>{t('poolCap')}</dt><dd>{number.format(selected.concurrency_cap)}</dd></div>
      <div><dt>{t('endpointPool')}</dt><dd>{poolName(selected)}</dd></div>
    </dl>
    {selected.trust === 'local' && selected.auth !== 'none' && selected.base_url.startsWith('http://') && <Callout kind="notice">{t('endpointKeyPlaintext')}</Callout>}
    {selected.pool?.enabled === false && <Callout kind="notice">{t('endpointPoolUnavailable')}</Callout>}
    <details className="registry-technical"><summary>{t('registryTechnical')}</summary>
      <dl className="pool-settings">
        <div><dt>{t('endpointAuth')}</dt><dd>{t(selected.auth === 'none' ? 'endpointKeyless' : selected.auth === 'bearer' ? 'endpointBearer' : 'endpointAnthropic')}</dd></div>
        <div><dt>{t('endpointQueue')}</dt><dd>{number.format(selected.queue_ms)}</dd></div>
        <div><dt>{t('endpointTransport')}</dt><dd>{number.format(selected.transport_ms)}</dd></div>
        <div><dt>{t('endpointRate')}</dt><dd>{selected.rate_per_minute === null ? t('endpointRateUnset') : number.format(selected.rate_per_minute)}</dd></div>
        <div><dt>{t('endpointRetries')}</dt><dd>{number.format(selected.retries)}</dd></div>
        <div><dt>{t('endpointId')}</dt><dd><code>{selected.id}</code></dd></div>
        <div><dt>{t('endpointRevision')}</dt><dd>{selected.version}</dd></div>
      </dl>
    </details>
  </>
  const list = <section className="pools-view" aria-labelledby="endpoints-heading">
    <h1 id="endpoints-heading" ref={heading} tabIndex={-1}>{t('endpoints')}</h1>
    <div className="pools-toolbar">
      <p>{t('endpointsHelp')}</p>
      <Button className="button primary" leftSection={<Icon name="plus" />} disabled={loading || !!failure || !page}
        onClick={(event) => setIntent({ source: event.currentTarget })}>{t('createEndpoint')}</Button>
    </div>
    {focusId && <Link to={endpointsRoute} onClick={() => { select(undefined); setHistory([]) }}>{t('endpointAll')}</Link>}
    <div aria-busy={loading}>
      {loading && <p role="status">{t('linksLoading')}</p>}
      {failure && <Callout>{t(failure)}</Callout>}
      {!loading && !failure && page?.endpoints.length === 0 && <p role="status">{t(focusId ? 'endpointMissing' : after ? 'noEndpointsPage' : 'noEndpoints')}</p>}
      {!!page?.endpoints.length && <ul className="pools-list" aria-label={t('endpoints')}>
        {page.endpoints.map((endpoint) => <li key={endpoint.id} className="pool-row">
          <div className="pool-summary"><strong><bdi>{endpoint.name}</bdi></strong><span><bdi>{endpoint.base_url}</bdi></span></div>
          <dl className="pool-settings"><div><dt>{t('poolCap')}</dt><dd>{number.format(endpoint.concurrency_cap)}</dd></div>
            <div><dt>{t('endpointPool')}</dt><dd>{poolName(endpoint)}</dd></div>
            <div><dt>{t('endpointCredential')}</dt><dd>{credentialStatus(endpoint)}</dd></div></dl>
          <div className="registry-row-actions">
            <Button className="button secondary" aria-label={t('endpointViewNamed', { name: endpoint.name })} disabled={loading}
              ref={selected?.id === endpoint.id ? selectedDetailsButton : undefined}
              aria-expanded={layout.open && selected?.id === endpoint.id} aria-controls={selected?.id === endpoint.id ? 'endpoint-inspector' : undefined}
              onClick={() => {
                select(endpoint.id); layout.show()
                requestAnimationFrame(() => document.getElementById('endpoint-inspector')?.focus())
              }}>{t('registryDetails')}</Button>
          <Button className="button secondary" aria-label={t('editNamedEndpoint', { name: endpoint.name })} disabled={loading}
            onClick={(event) => setIntent({ endpoint, source: event.currentTarget })}>{t('editEndpoint')}</Button>
          </div>

        </li>)}
      </ul>}
    </div>
    {failure !== 'endpointDenied' && <nav aria-label={t('endpointListControls')} className="pools-controls">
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
    {active && intent && page && <EndpointDialog endpoint={intent.endpoint} initialPool={intent.initialPool} credentialStorageAvailable={page.credentialStorageAvailable} snapshot={snapshot}
      verify={verify} change={change} reauthenticate={reauthenticate} close={close} complete={(id) => {
        toast(intent.endpoint ? 'endpointSaved' : 'endpointCreated')
        if (!intent.endpoint) {
          setHistory([])
          setIntent(undefined)
          setLoading(true)
          setParams({ endpoint: id }, { replace: true })
        } else close(true)
      }} />}
  </section>
  return <RegistrySplit id="endpoint-inspector" primary={list} detail={detail} layout={layout}
    name={selected && t('endpointViewNamed', { name: selected.name })} onClose={() => {
      layout.hide()
      requestAnimationFrame(() => (selectedDetailsButton.current?.offsetWidth ? selectedDetailsButton.current : heading.current)?.focus())
    }} />
}
