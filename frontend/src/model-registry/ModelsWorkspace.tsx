import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { Button } from '@mantine/core'
import { Link } from 'react-router'
import { useTranslation } from 'react-i18next'
import { identity, IdentityError, type Binding, type ConfigPage, type ModelConfigChange,
  type RegisteredModel, type Snapshot } from '../identity/api'
import { useFeedback } from '../shared/overlays'
import { Callout, Icon } from '../shared/ui'
import { ModelConfigDialog, type ModelEditor } from './ModelConfigDialog'
import { adapterLabels, operationLabels, settingValue, settingsFields } from './ModelSettings'
import { Verification } from './Verification'
import { RegistrySplit, type useRegistryDetails } from './RegistrySplit'
import './pools.css'
import './models.css'

export const modelsRoute = '/admin/model-services/models'
const authLabels = { none: 'endpointKeyless', bearer: 'endpointBearer', anthropic_key: 'endpointAnthropic' } as const

function Paging({ history, next, loading, change }: {
  history: string[]; next?: string | null; loading: boolean; change: (cursors: string[]) => void
}) {
  const { t } = useTranslation()
  if (!history.length && !next) return null
  return <>
    <Button className="button secondary" disabled={loading || !history.length} onClick={() => change(history.slice(0, -1))}>{t('previousPage')}</Button>
    <Button className="button secondary" disabled={loading || !next} onClick={() => { if (next) change([...history, next]) }}>{t('nextPage')}</Button>
  </>
}

function Settings({ entries }: { entries: [ReactNode, ReactNode][] }) {
  return <dl className="pool-settings model-settings">{entries.map(([label, value], i) => <div key={i}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
}

const bindingStatus = { configured: 'bindingNotVerified', incompatible: 'bindingIncompatible',
  'reference-unavailable': 'bindingReferenceUnavailable', 'capacity-review': 'bindingCapacityReview',
  'embedding-settings-incomplete': 'bindingEmbeddingPending', 'embedding-version-unknown': 'modelEmbeddingVersionUnknown' } as const

export function BindingDetails({ binding, model, edit, onUseDimension, guided, loading, active, snapshot, reauthenticate, denied }: {
  binding: Binding; model: Pick<RegisteredModel, 'id' | 'version' | 'name'>; edit: (source: HTMLElement) => void; loading: boolean; guided?: boolean; onUseDimension?: (dimension: number, trigger: HTMLElement) => void
  active: boolean; snapshot: Snapshot; reauthenticate: (password: string) => Promise<void>; denied: () => void
}) {
  const { t, i18n } = useTranslation()
  const number = new Intl.NumberFormat(i18n.language)
  const { endpoint } = binding
  const operation = t(operationLabels[binding.operation])
  return <article className="model-binding" aria-label={`${operation} · ${endpoint.name}`}>
    <div className="pools-toolbar"><h4>{operation}</h4>
      <Button className="button secondary" disabled={loading} onClick={(event) => edit(event.currentTarget)}
        aria-label={t('bindingEditNamed', { operation, route: endpoint.name })}>{t('bindingEdit')}</Button>
    </div>
    {binding.state === 'configured' || binding.state === 'embedding-settings-incomplete' || binding.state === 'embedding-version-unknown' ? <Verification
      key={`${binding.id}:${binding.version}:${model.id}:${model.version}:${endpoint.id}:${endpoint.version}`} selection={{ binding_id: binding.id, binding_version: binding.version,
        model_id: model.id, model_version: model.version, endpoint_id: endpoint.id, endpoint_version: endpoint.version, operation: binding.operation }}
      features={[...(binding.settings.vision === true ? ['vision'] as const : []), ...(binding.settings.tool_calls === true ? ['tool-call', 'tool-result'] as const : [])]}
      onUseDimension={binding.operation === 'dense_embedding' && settingValue(binding, 'dimension') == null ? onUseDimension : undefined}
      guided={guided} active={active} loading={loading} csrf={snapshot.csrf} onDenied={denied} targetName={`${model.name} · ${endpoint.name}`} fresh={snapshot.fresh} reauthenticate={reauthenticate} /> : <p>{t(bindingStatus[binding.state])}</p>}
    <Settings entries={[
      [t('bindingEndpoint'), <Link to={`/admin/model-services/endpoints?endpoint=${encodeURIComponent(endpoint.id)}`}><bdi>{endpoint.name}</bdi></Link>],
      [t('bindingEndpointCap'), number.format(endpoint.concurrency_cap)],
      [t('bindingRoutePool'), endpoint.pool ? <bdi>{endpoint.pool.name}{!endpoint.pool.enabled && ` · ${t('poolDisabled')}`}</bdi> : t('endpointNoPool')],
      [t('bindingPool'), binding.pool ? <bdi>{binding.pool.name}{!binding.pool.enabled && ` · ${t('poolDisabled')}`}</bdi> : t('bindingInheritCapacity')],
    ]} />
    <h5>{t('bindingSettings')}</h5>
    <Settings entries={settingsFields[binding.operation].map(({ key, label, choices }) => {
      const value = settingValue(binding, key)
      const choice = choices?.find(([opt]) => opt === value)?.[1]
      return [t(label), choice ? t(choice) : typeof value === 'boolean' ? t(value ? 'bindingDeclared' : 'bindingNotDeclared')
        : typeof value === 'number' ? number.format(value) : typeof value === 'string' && value !== '' ? <bdi className="model-exact">{value}</bdi> : t('endpointRateUnset')]
    })} />
    <details className="registry-technical"><summary>{t('registryTechnical')}</summary>
      <Settings entries={[
        [t('bindingAuth'), t(authLabels[endpoint.auth])],
        [t('bindingAdapter'), `${adapterLabels[binding.adapter_id] ?? binding.adapter_id} · v${binding.adapter_version}`],
        [t('bindingPath'), <code>{binding.path}</code>],
        [t('bindingConfiguredUrl'), <code>{endpoint.base_url}/{binding.path}</code>],
        [t('bindingIdentity'), <code>{binding.id}</code>],
        [t('endpointRevision'), binding.version],
      ]} />
    </details>
  </article>
}

export function ModelsWorkspace({ active, snapshot, verify, reauthenticate, change, layout }: {
  active: boolean; snapshot: Snapshot; verify: () => Promise<void>; reauthenticate: (password: string) => Promise<void>; change: (command: ModelConfigChange) => Promise<string>;
  layout: ReturnType<typeof useRegistryDetails>
}) {
  const { t } = useTranslation()
  const toast = useFeedback()
  const [cursor, setCursor] = useState<string[]>([])
  const [selected, setSelected] = useState<string>()
  const [savedId, setSavedId] = useState<string>()
  const [savedDetail, setSavedDetail] = useState<{ id: string; model?: RegisteredModel }>()
  const [page, setPage] = useState<ConfigPage<RegisteredModel>>()
  const [bindings, setBindings] = useState<{ model: string; page: ConfigPage<Binding> }>()
  const [bindingCursors, setBindingCursors] = useState<string[]>([])
  const [loadVersion, setLoadVersion] = useState(0)
  const [loading, setLoading] = useState(true)
  const [loadingBindings, setLoadingBindings] = useState(false)
  const [failure, setFailure] = useState<'modelReadFailed' | 'modelDenied'>()
  const [bindingsFailed, setBindingsFailed] = useState(false)
  const [editor, setEditor] = useState<ModelEditor>()
  const heading = useRef<HTMLHeadingElement>(null)
  const listTrigger = useRef<HTMLButtonElement>(null)
  const editTrigger = useRef<HTMLElement | null>(null)
  const accessReads = useRef(new AbortController())
  const after = cursor.at(-1) ?? ''
  const listedModel = page?.items.find(({ id }) => id === selected)
  const offPageId = savedId === selected && !listedModel ? savedId : undefined
  const offPageDetail = savedDetail?.id === offPageId ? savedDetail : undefined
  const model = listedModel ?? offPageDetail?.model
  const modelId = model?.id
  const bindingAfter = bindingCursors.at(-1) ?? ''
  const bindingPage = bindings?.model === modelId ? bindings?.page : undefined
  const knownEndpoints = new Set(bindingPage?.items.map(({ endpoint }) => endpoint.id))
  const suggestedEndpoint = bindingCursors.length === 0 && !bindingPage?.next && knownEndpoints.size === 1
    ? bindingPage?.items[0]?.endpoint : undefined
  const bindingsOpen = active && !!modelId && layout.open
  const setHasDetail = layout.setHasDetail
  useEffect(() => { setHasDetail(!!model || !!offPageId) }, [model, offPageId, setHasDetail])
  useEffect(() => { if (active) heading.current?.focus({ preventScroll: true }) }, [active])
  const denied = useCallback(() => {
    // A sibling read may have been authorized before this denial but still be in flight.
    accessReads.current.abort()
    accessReads.current = new AbortController()
    setEditor(undefined); setPage(undefined); setBindings(undefined); setSelected(undefined)
    setSavedId(undefined); setSavedDetail(undefined); setFailure('modelDenied'); void verify()
  }, [verify])
  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    const signal = AbortSignal.any([controller.signal, accessReads.current.signal])
    setLoading(true); setFailure(undefined)
    void identity.modelConfig('models', after, snapshot.csrf, signal).then((value) => {
      if (!signal.aborted) { setPage(value); setLoading(false) }
    }).catch((error: unknown) => {
      if (signal.aborted) return
      setLoading(false); setPage(undefined)
      if (error instanceof IdentityError && (error.kind === 'denied' || error.kind === 'unauthenticated')) denied()
      else setFailure('modelReadFailed')
    })
    return () => controller.abort()
  }, [active, after, snapshot.csrf, denied, loadVersion])
  useEffect(() => {
    // Auto-open a new model even when it sorts onto another page, without filtering the list.
    if (!active || !offPageId || loading || failure) return
    const controller = new AbortController()
    const signal = AbortSignal.any([controller.signal, accessReads.current.signal])
    void identity.modelConfig('models', '', snapshot.csrf, signal, offPageId).then(({ items }) => {
      if (!signal.aborted) setSavedDetail({ id: offPageId, model: items.find(({ id }) => id === offPageId) })
    }).catch((error: unknown) => {
      if (signal.aborted) return
      if (error instanceof IdentityError && (error.kind === 'denied' || error.kind === 'unauthenticated')) denied()
      else setSavedDetail({ id: offPageId })
    })
    return () => controller.abort()
  }, [active, offPageId, loading, failure, snapshot.csrf, denied, loadVersion])
  useEffect(() => {
    if (!bindingsOpen || !modelId) return
    const controller = new AbortController()
    const signal = AbortSignal.any([controller.signal, accessReads.current.signal])
    setLoadingBindings(true); setBindingsFailed(false)
    void identity.modelConfig('bindings', bindingAfter, snapshot.csrf, signal, modelId).then((value) => {
      if (!signal.aborted) { setBindings({ model: modelId, page: value }); setLoadingBindings(false) }
    }).catch((error: unknown) => {
      if (signal.aborted) return
      setLoadingBindings(false); setBindings(undefined)
      if (error instanceof IdentityError && (error.kind === 'denied' || error.kind === 'unauthenticated')) denied()
      else setBindingsFailed(true)
    })
    return () => controller.abort()
  }, [bindingsOpen, modelId, bindingAfter, snapshot.csrf, denied, loadVersion])
  function refresh() { setLoading(true); setLoadVersion((value) => value + 1) }
  function showEditor(next: ModelEditor, source: HTMLElement) { editTrigger.current = source; setEditor(next) }
  function closeEditor(reload: boolean) {
    setEditor(undefined)
    if (reload) refresh()
    requestAnimationFrame(() => {
      const source = editTrigger.current
      if (source?.isConnected && source.offsetWidth) source.focus({ preventScroll: true })
      else if (model && layout.open) document.getElementById('models-inspector')?.focus({ preventScroll: true })
      else heading.current?.focus({ preventScroll: true })
    })
  }
  const listName = t('registeredModels')
  function selectModel(id: string, justSaved = false) {
    if (id !== selected) {
      setBindingCursors([]); setBindings(undefined); setBindingsFailed(false)
      setSavedId(justSaved ? id : undefined); setSavedDetail(undefined)
    }
    setSelected(id); layout.show()
  }
  const detail = model ? <>
    <h3><bdi>{model.name}</bdi></h3>
    <Settings entries={[[t('modelExactId'), <bdi className="model-exact">{model.provider_model_id}</bdi>],
      ...(model.has_embeddings ? [[t('modelSemanticRevision'), model.model_revision ? <bdi>{model.model_revision}</bdi> : t('modelUnknownRevision')]] as [ReactNode, ReactNode][] : [])]} />
    <details className="registry-technical"><summary>{t('registryTechnical')}</summary>
      <Settings entries={[[t('modelIdentity'), <code>{model.id}</code>], [t('endpointRevision'), model.version]]} />
    </details>
    <div className="pools-toolbar model-binding-heading"><h4>{t('operationBindings')}</h4>
      <Button className="button secondary" leftSection={<Icon name="plus" />} disabled={loading || loadingBindings || bindingsFailed || !bindingPage}
        onClick={(event) => showEditor({ kind: 'bindings', model, endpoint: suggestedEndpoint }, event.currentTarget)}>{t('bindingAdd')}</Button></div>
    {loadingBindings && <p role="status">{t('linksLoading')}</p>}
    {bindingsFailed ? <Callout>{t('modelReadFailed')} <Button className="button secondary" onClick={refresh}>{t('retry')}</Button></Callout>
      : bindingPage?.items.length ? bindingPage.items.map((binding) => <BindingDetails key={binding.id} binding={binding} model={model} active={bindingsOpen} snapshot={snapshot} reauthenticate={reauthenticate} denied={denied}
        loading={loading || loadingBindings} onUseDimension={(dimension, source) => showEditor({ kind: 'bindings', model, record: binding, dimensionSuggestion: dimension }, source)}
        edit={(source) => showEditor({ kind: 'bindings', model, record: binding }, source)} />) : !loadingBindings && bindingPage && <p>{t('modelNoBindings')}</p>}
    <div className="pools-controls"><Paging history={bindingCursors} next={bindingPage?.next} loading={loadingBindings} change={(next) => {
      setLoadingBindings(true); setBindings(undefined); setBindingCursors(next)
    }} /></div>
  </> : offPageId ? (loading || !offPageDetail && !failure
    ? <p role="status">{t('linksLoading')}</p>
    : <Callout>{t('modelReadFailed')} <Button className="button secondary" onClick={refresh}>{t('retry')}</Button></Callout>) : undefined
  const list = <section className="pools-view" aria-labelledby="models-heading">
    <h1 id="models-heading" ref={heading} tabIndex={-1}>{t('modelRegistryTitle')}</h1>
    <div className="pools-toolbar"><p>{t('modelsHelp')} <Link to="/admin/model-services/endpoints">{t('endpoints')}</Link></p>
      <Button className="button primary" leftSection={<Icon name="plus" />} disabled={loading || !!failure}
        onClick={(event) => showEditor({ kind: 'register' }, event.currentTarget)}>{t('modelCreate')}</Button></div>
    <div aria-busy={loading}>
      {loading && <p role="status">{t('linksLoading')}</p>}
      {failure && <Callout>{t(failure)}</Callout>}
      {!loading && !failure && page?.items.length === 0 && <p role="status">{t(after ? 'modelEmptyPage' : 'modelEmpty')}</p>}
      {!!page?.items.length && <ul className="pools-list" aria-label={listName}>{page.items.map((item) => <li className="pool-row model-row" key={item.id}>
        <div className="pool-summary"><strong><bdi>{item.name}</bdi></strong>
          {item.provider_model_id !== item.name && <span><bdi className="model-exact">{item.provider_model_id}</bdi></span>}</div>
        <Settings entries={[
          [t('bindingOperation'), item.operations.length ? item.operations.map((op) => t(operationLabels[op])).join(' · ') : t('modelNoBindings')],
          [t('poolState'), item.has_embeddings && !item.model_revision ? t('modelListEmbeddingVersionNeeded') : t('modelListNotEnabled')],
        ]} />
        <div className="registry-row-actions">
          <Button className="button secondary" disabled={loading} aria-label={t('modelViewNamed', { name: item.name })}
            aria-controls="models-inspector" aria-expanded={layout.open && item.id === modelId} onClick={(event) => {
              listTrigger.current = event.currentTarget; selectModel(item.id)
              requestAnimationFrame(() => document.getElementById('models-inspector')?.focus({ preventScroll: true }))
            }}>{t('registryDetails')}</Button>
          <Button className="button secondary" disabled={loading} aria-label={t('modelEditNamed', { name: item.name })}
            onClick={(event) => showEditor({ kind: 'models', record: item }, event.currentTarget)}>{t('modelEditAction')}</Button>
        </div>
      </li>)}</ul>}
    </div>
    {failure !== 'modelDenied' && <nav aria-label={listName} className="pools-controls">
      <Button className="button secondary" disabled={loading} onClick={refresh}>{t('refreshLinks')}</Button>
      <Paging history={cursor} next={page?.next} loading={loading} change={(next) => {
        setLoading(true); setCursor(next)
      }} />
    </nav>}
  </section>
  return <>
    <RegistrySplit id="models-inspector" layout={layout} name={model?.name} primary={list} detail={detail} onClose={() => {
      layout.hide()
      requestAnimationFrame(() => (listTrigger.current?.isConnected ? listTrigger.current : heading.current)?.focus())
    }} />
    {active && editor && <ModelConfigDialog editor={editor} snapshot={snapshot} change={change} close={closeEditor} denied={denied} complete={(id) => {
      toast('modelSaved'); closeEditor(true)
      if (editor.kind === 'register') { selectModel(id, true); listTrigger.current = null }
    }} />}
  </>
}
