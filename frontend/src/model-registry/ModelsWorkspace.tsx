import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { Button } from '@mantine/core'
import { Link } from 'react-router'
import { useTranslation } from 'react-i18next'
import { identity, IdentityError, type Binding, type ConfigPage, type Deployment, type ModelConfigChange,
  type RegisteredModel, type Snapshot } from '../identity/api'
import { useFeedback } from '../shared/overlays'
import { Callout, Icon } from '../shared/ui'
import { ModelConfigDialog, type ModelEditor } from './ModelConfigDialog'
import { adapterLabels, operationLabels, settingValue, settingsFields } from './ModelSettings'
import { RegistrySplit, type useRegistryDetails } from './RegistrySplit'
import './pools.css'
import './models.css'

export const modelsRoute = '/admin/model-services/models'
type Kind = 'models' | 'deployments'
const sections = ['models', 'deployments'] as const
const emptyCursors: string[] = []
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

function BindingDetails({ binding, edit, openDeployment }: {
  binding: Binding; edit: (source: HTMLElement) => void; openDeployment: (id: string) => void
}) {
  const { t, i18n } = useTranslation()
  const number = new Intl.NumberFormat(i18n.language)
  const { endpoint, deployment } = binding
  const operation = t(operationLabels[binding.operation])
  return <article className="model-binding" aria-label={`${operation} · ${endpoint.name} · ${deployment.name}`}>
    <div className="pools-toolbar"><h4>{operation}</h4>
      <Button className="button secondary" onClick={(event) => edit(event.currentTarget)}
        aria-label={t('bindingEditNamed', { operation, route: endpoint.name, deployment: deployment.name })}>{t('bindingEdit')}</Button>
    </div>
    <p>{t(binding.state === 'incompatible' ? 'bindingIncompatible' : binding.state === 'reference-unavailable'
      ? 'bindingReferenceUnavailable' : 'bindingNotVerified')}</p>
    <Settings entries={[
      [t('bindingEndpoint'), <Link to={`/admin/model-services/endpoints?endpoint=${encodeURIComponent(endpoint.id)}`}><bdi>{endpoint.name}</bdi></Link>],
      [t('bindingAuth'), t(authLabels[endpoint.auth])],
      [t('bindingRoutePool'), endpoint.pool ? <bdi>{endpoint.pool.name}{!endpoint.pool.enabled && ` · ${t('poolDisabled')}`}</bdi> : t('endpointNoPool')],
    ]} />
    <Settings entries={[
      [t('bindingDeployment'), <button className="model-related" type="button" onClick={() => openDeployment(deployment.id)}><bdi>{deployment.name}</bdi></button>],
      [t('deploymentConcurrencyCap'), number.format(deployment.concurrency_cap)],
      [t('deploymentPool'), deployment.pool ? <bdi>{deployment.pool.name}{!deployment.pool.enabled && ` · ${t('poolDisabled')}`}</bdi> : t('endpointNoPool')],
    ]} />
    <Settings entries={[
      [t('bindingAdapter'), `${adapterLabels[binding.adapter_id] ?? binding.adapter_id} · v${binding.adapter_version}`],
      [t('bindingPath'), <code>{binding.path}</code>],
    ]} />
    <Settings entries={[[t('bindingConfiguredUrl'), <code>{endpoint.base_url}/{binding.path}</code>]]} />
    <h5>{t('bindingSettings')}</h5>
    <Settings entries={settingsFields[binding.operation].map(({ key, label, choices }) => {
      const value = settingValue(binding, key)
      const choice = choices?.find(([opt]) => opt === value)?.[1]
      return [t(label), choice ? t(choice) : typeof value === 'boolean' ? t(value ? 'bindingDeclared' : 'bindingNotDeclared')
        : typeof value === 'number' ? number.format(value) : typeof value === 'string' && value !== '' ? <bdi className="model-exact">{value}</bdi> : t('endpointRateUnset')]
    })} />
    <p className="pool-reference">{t('bindingIdentity')}: <code>{binding.id}</code> · {t('modelConfigVersion', { version: binding.version })}</p>
  </article>
}

export function ModelsWorkspace({ active, snapshot, verify, change, layout }: {
  active: boolean; snapshot: Snapshot; verify: () => Promise<void>; change: (command: ModelConfigChange) => Promise<string>;
  layout: ReturnType<typeof useRegistryDetails>
}) {
  const { t, i18n } = useTranslation()
  const number = new Intl.NumberFormat(i18n.language)
  const toast = useFeedback()
  const [kind, setKind] = useState<Kind>('models')
  const [cursor, setCursor] = useState<Record<Kind, string[]>>({ models: [], deployments: [] })
  const [selected, setSelected] = useState<Partial<Record<Kind, string>>>({})
  const [deploymentScope, setDeploymentScope] = useState<string>()
  const [result, setResult] = useState<{ kind: Kind; scope?: string; page: ConfigPage<RegisteredModel | Deployment> }>()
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
  const scope = kind === 'deployments' ? deploymentScope : undefined
  const currentCursors = scope ? emptyCursors : cursor[kind]
  const after = currentCursors.at(-1) ?? ''
  const page = result?.kind === kind && result.scope === scope ? result.page : undefined
  const record = page?.items.find(({ id }) => id === selected[kind])
  const model = record && 'provider_model_id' in record ? record : undefined
  const deployment = record && 'concurrency_cap' in record ? record : undefined
  const modelId = model?.id
  const bindingAfter = bindingCursors.at(-1) ?? ''
  const bindingPage = bindings?.model === modelId ? bindings?.page : undefined
  const bindingsOpen = active && !!modelId && layout.open
  const setHasDetail = layout.setHasDetail
  useEffect(() => { setHasDetail(!!record) }, [record, setHasDetail])
  useEffect(() => { if (active) heading.current?.focus({ preventScroll: true }) }, [active])
  const denied = useCallback(() => {
    setEditor(undefined); setResult(undefined); setBindings(undefined); setSelected({}); setFailure('modelDenied'); void verify()
  }, [verify])
  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    setLoading(true); setFailure(undefined)
    void identity.modelConfig(kind, after, snapshot.csrf, controller.signal, scope).then((value) => {
      if (!controller.signal.aborted) { setResult({ kind, scope, page: value }); setLoading(false) }
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return
      setLoading(false); setResult(undefined)
      if (error instanceof IdentityError && (error.kind === 'denied' || error.kind === 'unauthenticated')) denied()
      else setFailure('modelReadFailed')
    })
    return () => controller.abort()
  }, [active, kind, after, snapshot.csrf, denied, loadVersion, scope])
  useEffect(() => {
    if (!bindingsOpen || !modelId) return
    const controller = new AbortController()
    setLoadingBindings(true); setBindingsFailed(false)
    void identity.modelConfig('bindings', bindingAfter, snapshot.csrf, controller.signal, modelId).then((value) => {
      if (!controller.signal.aborted) { setBindings({ model: modelId, page: value }); setLoadingBindings(false) }
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return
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
      else if (record && layout.open) document.getElementById('models-inspector')?.focus({ preventScroll: true })
      else heading.current?.focus({ preventScroll: true })
    })
  }
  const listName = kind === 'models' ? 'registeredModels' : 'servingDeployments'
  function switchList(next: Kind) {
    if (kind === next && !scope) return
    setLoading(true); setKind(next); setDeploymentScope(undefined)
  }
  const detail = model ? <>
    <h3><bdi>{model.name}</bdi></h3>
    <Settings entries={[[t('modelExactId'), <bdi className="model-exact">{model.provider_model_id}</bdi>],
      [t('modelSemanticRevision'), model.model_revision ? <bdi>{model.model_revision}</bdi> : t('modelUnknownRevision')]]} />
    <p className="pool-reference">{t('modelIdentity')}: <code>{model.id}</code> · {t('modelConfigVersion', { version: model.version })}</p>
    <div className="pools-toolbar model-binding-heading"><h4>{t('operationBindings')}</h4>
      <Button className="button secondary" leftSection={<Icon name="plus" />} disabled={loading || loadingBindings || bindingsFailed}
        onClick={(event) => showEditor({ kind: 'bindings', model }, event.currentTarget)}>{t('bindingAdd')}</Button></div>
    {loadingBindings && <p role="status">{t('linksLoading')}</p>}
    {bindingsFailed ? <Callout>{t('modelReadFailed')} <Button className="button secondary" onClick={refresh}>{t('retry')}</Button></Callout>
      : bindingPage?.items.length ? bindingPage.items.map((binding) => <BindingDetails key={binding.id} binding={binding}
        edit={(source) => { if (!loading && !loadingBindings) showEditor({ kind: 'bindings', model, record: binding }, source) }}
        openDeployment={(id) => {
          setLoading(true); setDeploymentScope(id); setKind('deployments'); setSelected((value) => ({ ...value, deployments: id }))
          listTrigger.current = null
        }} />) : !loadingBindings && bindingPage && <p>{t('modelNoBindings')}</p>}
    <div className="pools-controls"><Paging history={bindingCursors} next={bindingPage?.next} loading={loadingBindings} change={(next) => {
      setLoadingBindings(true); setBindings(undefined); setBindingCursors(next)
    }} /></div>
  </> : deployment ? <>
    <h3><bdi>{deployment.name}</bdi></h3>
    <Settings entries={[[t('poolCap'), number.format(deployment.concurrency_cap)],
      [t('poolState'), t(deployment.enabled ? 'poolEnabled' : 'poolDisabled')],
      [t('deploymentPool'), deployment.pool ? <bdi>{deployment.pool.name}{!deployment.pool.enabled && ` · ${t('poolDisabled')}`}</bdi> : t('endpointNoPool')]]} />
    <p>{t('deploymentCapHelp')}</p>
    <p className="pool-reference">{t('deploymentIdentity')}: <code>{deployment.id}</code> · {t('modelConfigVersion', { version: deployment.version })}</p>
  </> : undefined
  const list = <section className="pools-view" aria-labelledby="models-heading">
    <h1 id="models-heading" ref={heading} tabIndex={-1}>{t('modelRegistryTitle')}</h1>
    <div className="pools-controls" role="group" aria-label={t('modelRegistryTitle')}>
      {sections.map((section) => <Button className={`button ${kind === section ? 'primary' : 'secondary'}`} key={section}
        aria-pressed={kind === section} onClick={() => switchList(section)}>{t(section === 'models' ? 'registeredModels' : 'servingDeployments')}</Button>)}
      {scope && <Button className="button secondary" onClick={() => switchList('deployments')}>{t('modelAllDeployments')}</Button>}
    </div>
    <div className="pools-toolbar"><p>{t(kind === 'models' ? 'modelsHelp' : 'deploymentsHelp')}{kind === 'models' && <> <Link to="/admin/model-services/endpoints">{t('endpoints')}</Link></>}</p>
      <Button className="button primary" leftSection={<Icon name="plus" />} disabled={loading || !!failure}
        onClick={(event) => showEditor({ kind }, event.currentTarget)}>{t(kind === 'models' ? 'modelCreate' : 'deploymentCreate')}</Button></div>
    <div aria-busy={loading}>
      {loading && <p role="status">{t('linksLoading')}</p>}
      {failure && <Callout>{t(failure)}</Callout>}
      {!loading && !failure && page?.items.length === 0 && <p role="status">{t(scope || after ? 'modelEmptyPage' : kind === 'models' ? 'modelEmpty' : 'deploymentEmpty')}</p>}
      {!!page?.items.length && <ul className="pools-list" aria-label={t(listName)}>{page.items.map((item) => {
        const isModel = 'provider_model_id' in item
        const target = isModel ? item.name : `${item.name} · ${t('modelChoiceCap', { cap: item.concurrency_cap })} · ${item.pool?.name ?? t('endpointNoPool')} · ${item.id}`
        return <li className="pool-row model-row" key={item.id}>
          <div className="pool-summary"><strong><bdi>{item.name}</bdi></strong>
            {isModel ? <span><bdi className="model-exact">{item.provider_model_id}</bdi></span>
              : <span>{t('deploymentIdentity')}: <code>{item.id}</code></span>}</div>
          <Settings entries={isModel ? [[t('modelSemanticRevision'), item.model_revision ? <bdi>{item.model_revision}</bdi> : t('modelUnknownRevision')]]
            : [[t('poolCap'), number.format(item.concurrency_cap)], [t('poolState'), t(item.enabled ? 'poolEnabled' : 'poolDisabled')],
              [t('deploymentPool'), item.pool ? <bdi>{item.pool.name}{!item.pool.enabled && ` · ${t('poolDisabled')}`}</bdi> : t('endpointNoPool')]]} />
          <div className="registry-row-actions">
            <Button className="button secondary" disabled={loading} aria-label={t('modelViewNamed', { name: target })}
              aria-controls="models-inspector" aria-expanded={layout.open && item.id === record?.id} onClick={(event) => {
                listTrigger.current = event.currentTarget
                if (kind === 'models' && item.id !== selected.models) { setBindingCursors([]); setBindings(undefined); setBindingsFailed(false) }
                setSelected((value) => ({ ...value, [kind]: item.id })); layout.show()
                requestAnimationFrame(() => document.getElementById('models-inspector')?.focus({ preventScroll: true }))
              }}>{t('registryDetails')}</Button>
            <Button className="button secondary" disabled={loading} aria-label={t('modelEditNamed', { name: target })} onClick={(event) => showEditor(isModel
              ? { kind: 'models', record: item } : { kind: 'deployments', record: item }, event.currentTarget)}>{t('modelEditAction')}</Button>
          </div>
        </li>
      })}</ul>}
    </div>
    {failure !== 'modelDenied' && <nav aria-label={t(listName)} className="pools-controls">
      <Button className="button secondary" disabled={loading} onClick={refresh}>{t('refreshLinks')}</Button>
      <Paging history={currentCursors} next={page?.next} loading={loading} change={(next) => {
        setLoading(true); setCursor({ ...cursor, [kind]: next })
      }} />
    </nav>}
  </section>
  return <>
    <RegistrySplit id="models-inspector" layout={layout} name={record?.name} primary={list} detail={detail} onClose={() => {
      layout.hide()
      requestAnimationFrame(() => (listTrigger.current?.isConnected ? listTrigger.current : heading.current)?.focus())
    }} />
    {active && editor && <ModelConfigDialog editor={editor} snapshot={snapshot} change={change} close={closeEditor} denied={denied} complete={() => {
      toast('modelSaved'); closeEditor(true)
    }} />}
  </>
}
