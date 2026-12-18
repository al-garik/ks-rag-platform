import { useEffect, useRef, useState } from 'react'
import { Button } from '@mantine/core'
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
  const [history, setHistory] = useState<string[]>([])
  const [revision, setRevision] = useState(0)
  const [page, setPage] = useState<Page>()
  const [loading, setLoading] = useState(true)
  const [failure, setFailure] = useState<'endpointDenied' | 'endpointReadFailed'>()
  const [intent, setIntent] = useState<{ endpoint?: Endpoint; source: HTMLElement }>()
  const heading = useRef<HTMLHeadingElement>(null)
  const after = history.at(-1) ?? ''
  const refresh = () => { setLoading(true); setRevision((value) => value + 1) }
  useEffect(() => { if (active) heading.current?.focus({ preventScroll: true }) }, [active])
  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    setLoading(true)
    setFailure(undefined)
    void identity.endpoints(after, snapshot.csrf, controller.signal).then((value) => {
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
  }, [active, after, revision, snapshot.csrf, verify])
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
  return <section className="pools-view" aria-labelledby="endpoints-heading">
    <h1 id="endpoints-heading" ref={heading} tabIndex={-1}>{t('endpoints')}</h1>
    <div className="pools-toolbar">
      <p>{t('endpointsHelp')}</p>
      <Button className="button primary" leftSection={<Icon name="plus" />} disabled={loading || !!failure || !page}
        onClick={(event) => setIntent({ source: event.currentTarget })}>{t('createEndpoint')}</Button>
    </div>
    <div aria-busy={loading}>
      {loading && <p role="status">{t('linksLoading')}</p>}
      {failure && <Callout>{t(failure)}</Callout>}
      {!loading && !failure && page?.endpoints.length === 0 && <p role="status">{t(after ? 'noEndpointsPage' : 'noEndpoints')}</p>}
      {!!page?.endpoints.length && <ul className="pools-list" aria-label={t('endpoints')}>
        {page.endpoints.map((endpoint) => <li key={endpoint.id} className="pool-row">
          <div className="pool-summary"><strong><bdi>{endpoint.name}</bdi></strong><span><bdi>{endpoint.base_url}</bdi></span></div>
          <dl className="pool-settings"><div><dt>{t('poolCap')}</dt><dd>{number.format(endpoint.concurrency_cap)}</dd></div>
            <div><dt>{t('endpointCredential')}</dt><dd>{t(endpoint.auth === 'none' ? 'endpointKeyless' : endpoint.credential_configured ? 'endpointStored' : 'endpointMissingCredential')}</dd></div></dl>
          <Button className="button secondary" aria-label={t('editNamedEndpoint', { name: endpoint.name })} disabled={loading}
            onClick={(event) => setIntent({ endpoint, source: event.currentTarget })}>{t('editEndpoint')}</Button>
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
    {active && intent && page && <EndpointDialog endpoint={intent.endpoint} adapters={page.adapters} snapshot={snapshot}
      verify={verify} change={change} reauthenticate={reauthenticate} close={close} complete={() => {
        toast(intent.endpoint ? 'endpointSaved' : 'endpointCreated')
        if (!intent.endpoint) setHistory([])
        close(true)
      }} />}
  </section>
}
