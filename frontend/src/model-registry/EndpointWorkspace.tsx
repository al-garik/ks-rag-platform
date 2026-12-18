import { useEffect, useRef, useState } from 'react'
import { Button } from '@mantine/core'
import { useSearchParams, Link } from 'react-router'
import { useTranslation } from 'react-i18next'
import { identity, IdentityError, type Endpoint, type EndpointChange, type Snapshot } from '../identity/api'
import { useFeedback } from '../shared/overlays'
import { Callout, Icon } from '../shared/ui'
import { EndpointDialog } from './EndpointDialog'
import './pools.css'
import './endpoints.css'

export const endpointsRoute = '/admin/model-services/endpoints'
type Page = Awaited<ReturnType<typeof identity.endpoints>>

export function EndpointWorkspace({ active, snapshot, verify, reauthenticate, change }: {
  active: boolean; snapshot: Snapshot; verify: () => Promise<void>; reauthenticate: (password: string) => Promise<void>
  change: (change: EndpointChange) => Promise<void>
}) {
  const { t, i18n } = useTranslation()
  const toast = useFeedback()
  const [params, setParams] = useSearchParams()
  const requested = params.get('endpoint')
  const focusId = requested && /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(requested) ? requested : null
  const [selection, select] = useState<string>()
  const [history, setHistory] = useState<string[]>([])
  const [revision, setRevision] = useState(0)
  const [page, setPage] = useState<Page>()
  const [loading, setLoading] = useState(true)
  const [failure, setFailure] = useState<'endpointDenied' | 'endpointReadFailed'>()
  const [intent, setIntent] = useState<{ endpoint?: Endpoint; source: HTMLElement }>()
  const heading = useRef<HTMLHeadingElement>(null)
  const after = focusId ? '' : history.at(-1) ?? ''
  const refresh = () => { setLoading(true); setRevision((value) => value + 1) }
  useEffect(() => { if (active) heading.current?.focus({ preventScroll: true }) }, [active])
  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    setLoading(true)
    setFailure(undefined)
    void identity.endpoints(after, snapshot.csrf, controller.signal, focusId ? { endpoint_id: focusId } : undefined).then((value) => {
      if (controller.signal.aborted) return
      setPage(value)
      setLoading(false)
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return
      const denied = error instanceof IdentityError && (error.kind === 'denied' || error.kind === 'unauthenticated')
      setPage(undefined)
      if (denied) { setIntent(undefined); void verify() }
      setFailure(denied ? 'endpointDenied' : 'endpointReadFailed')
      setLoading(false)
    })
    return () => controller.abort()
  }, [active, after, revision, snapshot.csrf, verify, focusId])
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
  const credentialStatus = (endpoint: Endpoint) => t(endpoint.auth === 'none' ? 'endpointNoCredentialRequired' : endpoint.credential_configured ? 'endpointStored' : 'endpointMissingCredential')
  const poolName = (endpoint: Endpoint) => endpoint.pool ? <><bdi>{endpoint.pool.name}</bdi>{!endpoint.pool.enabled && ` · ${t('poolDisabled')}`}</> : t('endpointNoPool')
  return <section className="pools-view" aria-labelledby="endpoints-heading">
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
              aria-expanded={selected?.id === endpoint.id} aria-controls={selected?.id === endpoint.id ? 'endpoint-inspector' : undefined}
              onClick={() => {
                if (focusId && selected?.id === endpoint.id) setParams({})
                select(selected?.id === endpoint.id ? undefined : endpoint.id)
              }}>{t('registryDetails')}</Button>
          <Button className="button secondary" aria-label={t('editNamedEndpoint', { name: endpoint.name })} disabled={loading}
            onClick={(event) => setIntent({ endpoint, source: event.currentTarget })}>{t('editEndpoint')}</Button>
          </div>
          {selected?.id === endpoint.id && <section id="endpoint-inspector" className="registry-detail" aria-label={t('endpointViewNamed', { name: endpoint.name })}>
            <p>{t('endpointSaveOnly')}</p>
            <dl className="pool-settings">
              <div><dt>{t('endpointBase')}</dt><dd><bdi>{endpoint.base_url}</bdi></dd></div>
              <div><dt>{t('endpointTrust')}</dt><dd>{t(endpoint.trust === 'local' ? 'endpointLocal' : 'endpointExternal')}</dd></div>
              <div><dt>{t('endpointAuth')}</dt><dd>{t(endpoint.auth === 'none' ? 'endpointKeyless' : endpoint.auth === 'bearer' ? 'endpointBearer' : 'endpointAnthropic')}</dd></div>
              <div><dt>{t('endpointCredential')}</dt><dd>{credentialStatus(endpoint)}</dd></div>
              <div><dt>{t('poolCap')}</dt><dd>{number.format(endpoint.concurrency_cap)}</dd></div>
              <div><dt>{t('endpointPool')}</dt><dd>{poolName(endpoint)}</dd></div>
              <div><dt>{t('endpointQueue')}</dt><dd>{number.format(endpoint.queue_ms)}</dd></div>
              <div><dt>{t('endpointTransport')}</dt><dd>{number.format(endpoint.transport_ms)}</dd></div>
              <div><dt>{t('endpointRate')}</dt><dd>{endpoint.rate_per_minute === null ? t('endpointRateUnset') : number.format(endpoint.rate_per_minute)}</dd></div>
              <div><dt>{t('endpointRetries')}</dt><dd>{number.format(endpoint.retries)}</dd></div>
              <div><dt>{t('endpointId')}</dt><dd><code>{endpoint.id}</code></dd></div>
              <div><dt>{t('endpointRevision')}</dt><dd>{endpoint.version}</dd></div>
            </dl>
          </section>}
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
    {active && intent && page && <EndpointDialog endpoint={intent.endpoint} credentialStorageAvailable={page.credentialStorageAvailable} snapshot={snapshot}
      verify={verify} change={change} reauthenticate={reauthenticate} close={close} complete={() => {
        toast(intent.endpoint ? 'endpointSaved' : 'endpointCreated')
        if (!intent.endpoint) setHistory([])
        close(true)
      }} />}
  </section>
}
