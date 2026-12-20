import { useEffect, useId, useRef, useState } from 'react'
import { Button } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { identity, IdentityError, type ConfigPage, type Endpoint, type EndpointBinding, type ModelConfigChange, type Snapshot, type TeiInspection } from '../identity/api'
import { useFeedback } from '../shared/overlays'
import { Callout } from '../shared/ui'
import { ModelConfigDialog, type ModelEditor } from './ModelConfigDialog'
import { operationLabels } from './ModelSettings'
import { BindingDetails } from './ModelsWorkspace'
import { Verification } from './Verification'

export function EndpointModels({ endpoint, active, loading, snapshot, onDenied, reauthenticate, change }: {
  endpoint: Endpoint; active: boolean; loading: boolean; snapshot: Snapshot; onDenied: () => void;
  reauthenticate: (password: string) => Promise<void>; change: (command: ModelConfigChange) => Promise<string>
}) {
  const { t } = useTranslation()
  const toast = useFeedback()
  const [editor, setEditor] = useState<ModelEditor>()
  const trigger = useRef<HTMLElement | null>(null)
  const testHeading = useRef<HTMLHeadingElement>(null)
  const activeBindingPanel = useId()
  const [preferred, setPreferred] = useState<string>()
  const [selection, select] = useState<string>()
  const [page, setPage] = useState<ConfigPage<EndpointBinding>>()
  const [extra, setExtra] = useState<EndpointBinding[]>()
  const [loadVersion, refresh] = useState(0)
  const [cursors, setCursors] = useState<string[]>([])
  const [reading, setReading] = useState(true)
  const [failed, setFailed] = useState(false)
  const cursor = cursors.at(-1) ?? ''
  const rows = [...(page?.items ?? []), ...(extra ?? []).filter(({ id }) => !page?.items.some((binding) => binding.id === id))]
  const selected = rows.find(({ id }) => id === selection) ?? rows.find(({ model }) => model.id === preferred)

  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    const { signal } = controller
    setReading(true); setFailed(false)
    void identity.modelConfig('endpoint-bindings', cursor, snapshot.csrf, signal, endpoint.id).then(async (value) => {
      const outside = preferred && !value.items.some(({ model }) => model.id === preferred)
        ? await identity.modelConfig('endpoint-bindings', '', snapshot.csrf, signal, endpoint.id, preferred) : undefined
      if (!signal.aborted) { setPage(value); setExtra(outside?.items); setReading(false) }
    }).catch((error: unknown) => {
      if (signal.aborted) return
      setPage(undefined); setExtra(undefined); setReading(false); setFailed(true)
      if (error instanceof IdentityError && (error.kind === 'denied' || error.kind === 'unauthenticated')) {
        setEditor(undefined); onDenied()
      }
    })
    return () => controller.abort()
  }, [active, endpoint.id, cursor, loadVersion, onDenied, preferred, snapshot.csrf])

  function open(next: ModelEditor, source: HTMLElement) { trigger.current = source; setEditor(next) }
  function add(source: HTMLElement, providerId?: string) {
    open({ kind: 'register', endpoint, providerId, keepEndpoint: true }, source)
  }
  function useInspected(info: TeiInspection, source: HTMLElement) {
    if (!info.operation) return
    const existing = rows.find((binding) => binding.model.provider_model_id === info.model_id && binding.operation === info.operation)
    if (existing) {
      select(existing.id)
      setPreferred(undefined)
      // Do not change a saved explicit revision; a suggestion is an editable draft only.
      if (!existing.model.model_revision && info.model_revision && info.operation !== 'rerank') {
        open({ kind: 'models', record: { ...existing.model, has_embeddings: true, operations: [existing.operation] }, revisionSuggestion: info.model_revision }, source)
      } else if (info.operation === 'rerank' && existing.adapter_id !== 'tei-native-rerank') {
        open({ kind: 'bindings', model: existing.model, record: existing, adapterSuggestion: 'tei-native-rerank@1' }, source)
      } else testHeading.current?.focus()
      return
    }
    open({ kind: 'register', endpoint, providerId: info.model_id, keepEndpoint: true, inspection: info }, source)
  }
  function close(reload: boolean) {
    setEditor(undefined)
    if (reload) refresh((count) => count + 1)
    requestAnimationFrame(() => { if (trigger.current?.isConnected) trigger.current.focus({ preventScroll: true }) })
  }

  return <>
    <h4>{t('endpointConnectionStep')}</h4>
    <Verification selection={{ endpoint_id: endpoint.id, endpoint_version: endpoint.version }} active={active} guided loading={loading} csrf={snapshot.csrf}
      onDenied={onDenied} targetName={endpoint.name} fresh={snapshot.fresh} reauthenticate={reauthenticate}
      preferBinding={rows.length > 0 && rows.every((row) => row.operation !== 'chat')}
      preferNative={rows.some((row) => row.adapter_id === 'tei-embed-sparse' || row.adapter_id === 'tei-native-rerank')}
      onAddDiscovered={(id, source) => add(source, id)}
      onUseInspection={endpoint.auth === 'none' && endpoint.trust === 'local' ? useInspected : undefined} />
    <section className="endpoint-model-work" aria-label={t('endpointModels')} aria-busy={reading}>
      <h4 ref={testHeading} tabIndex={-1}>{t('endpointModels')}</h4>
      <Button className="button secondary" disabled={!active || loading || endpoint.pool?.enabled === false} onClick={(event) => add(event.currentTarget)}>{t('endpointManualModel')}</Button>
      {reading && <p role="status">{t('linksLoading')}</p>}
      {failed && <Callout>{t('endpointModelReadFailed')} <Button type="button" className="button secondary" onClick={() => refresh((count) => count + 1)}>{t('retry')}</Button></Callout>}
      {!reading && !failed && rows.length === 0 && <p>{t('endpointModelsEmpty')}</p>}
      {selected && selected.endpoint.version === endpoint.version && <section className="endpoint-selected-binding" id={activeBindingPanel} aria-label={selected.model.name}>
        <p><strong><bdi>{selected.model.name}</bdi></strong> · <bdi>{selected.model.provider_model_id}</bdi></p>
        <BindingDetails key={selected.id} guided binding={selected} model={selected.model}
        active={active} loading={loading || reading} snapshot={snapshot} reauthenticate={reauthenticate} denied={onDenied}
        onUseDimension={(dimension, source) => open({ kind: 'bindings', model: selected.model, record: selected, dimensionSuggestion: dimension }, source)}
        edit={(source) => open({ kind: 'bindings', model: selected.model, record: selected }, source)} />
      </section>}
      {rows.length > 0 && <ul className="endpoint-binding-choices">{rows.map((binding) => <li key={binding.id}>
        <Button className="button secondary" aria-expanded={selected?.id === binding.id} aria-controls={selected?.id === binding.id ? activeBindingPanel : undefined} disabled={reading}
          aria-label={t('endpointModelTest', { name: `${binding.model.name} · ${t(operationLabels[binding.operation])}` })}
          onClick={() => { setPreferred(undefined); select(binding.id); requestAnimationFrame(() => testHeading.current?.focus()) }}>
          <bdi>{binding.model.name}</bdi>{' · '}{t(operationLabels[binding.operation])}
        </Button>
      </li>)}</ul>}
      {(cursors.length > 0 || page?.next) && <div className="pools-controls">
        <Button className="button secondary" disabled={reading || !cursors.length} onClick={() => setCursors(cursors.slice(0, -1))}>{t('previousPage')}</Button>
        <Button className="button secondary" disabled={reading || !page?.next} onClick={() => { if (page?.next) setCursors([...cursors, page.next]) }}>{t('nextPage')}</Button>
      </div>}

    </section>
    {active && editor && <ModelConfigDialog editor={editor} snapshot={snapshot} change={change} close={close} denied={onDenied}
      complete={(id) => {
        toast('modelSaved')
        if (editor.kind === 'register') { setPreferred(id); select(undefined) }
        close(true)
        requestAnimationFrame(() => testHeading.current?.focus())
      }} />}
  </>
}
