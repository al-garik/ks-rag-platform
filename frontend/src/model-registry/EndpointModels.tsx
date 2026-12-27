import { useEffect, useRef, useState } from 'react'
import { Button } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { identity, IdentityError, type ConfigPage, type Endpoint, type EndpointBinding, type ModelConfigChange, type Snapshot } from '../identity/api'
import { DataSurface, ListMessage, RecordLabel, StatusBadge } from '../shared/composition'
import { useFeedback } from '../shared/overlays'
import { Callout, Icon } from '../shared/ui'
import { ModelConfigDialog, type ModelEditor } from './ModelConfigDialog'
import { operationLabels } from './ModelSettings'

const bindingLabels = {
  configured: 'configuredOnly', incompatible: 'bindingIncompatible', 'reference-unavailable': 'bindingReferenceUnavailable',
  'capacity-review': 'bindingCapacityReview', 'embedding-settings-incomplete': 'bindingEmbeddingPending', 'embedding-version-unknown': 'modelEmbeddingVersionUnknown',
} as const

export function EndpointModels({ endpoint, active, loading, snapshot, onDenied, change }: {
  endpoint: Endpoint; active: boolean; loading: boolean; snapshot: Snapshot; onDenied: () => void
  change: (command: ModelConfigChange) => Promise<string>
}) {
  const { t } = useTranslation()
  const toast = useFeedback()
  const [editor, setEditor] = useState<ModelEditor>()
  const trigger = useRef<HTMLElement | null>(null)
  const [registered, setRegistered] = useState<string>()
  const [page, setPage] = useState<ConfigPage<EndpointBinding>>()
  const [extra, setExtra] = useState<EndpointBinding[]>([])
  const [loadVersion, refresh] = useState(0)
  const [cursors, setCursors] = useState<string[]>([])
  const [reading, setReading] = useState(true)
  const [failed, setFailed] = useState(false)
  const cursor = cursors.at(-1) ?? ''
  const rows = [...(page?.items ?? []), ...extra.filter(({ id }) => !page?.items.some(binding => binding.id === id))]

  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    const { signal } = controller
    setReading(true); setFailed(false)
    void identity.modelConfig('endpoint-bindings', cursor, snapshot.csrf, signal, endpoint.id).then(async value => {
      const outside = registered && !cursor && !value.items.some(({ model }) => model.id === registered)
        ? await identity.modelConfig('endpoint-bindings', '', snapshot.csrf, signal, endpoint.id, registered) : undefined
      if (!signal.aborted) { setPage(value); setExtra(outside?.items ?? []); setReading(false) }
    }).catch((error: unknown) => {
      if (signal.aborted) return
      setPage(undefined); setExtra([]); setReading(false); setFailed(true)
      if (error instanceof IdentityError && (error.kind === 'denied' || error.kind === 'unauthenticated')) {
        setEditor(undefined); onDenied()
      }
    })
    return () => controller.abort()
  }, [active, endpoint.id, cursor, loadVersion, onDenied, registered, snapshot.csrf])

  function open(next: ModelEditor, source: HTMLElement) { trigger.current = source; setEditor(next) }
  function close(reload: boolean) {
    setEditor(undefined)
    if (reload) refresh(count => count + 1)
    requestAnimationFrame(() => { if (trigger.current?.isConnected && trigger.current.getClientRects().length) trigger.current.focus({ preventScroll: true }) })
  }

  return <DataSurface title={t('registeredModels')} tools={<Button className="button secondary" leftSection={<Icon name="plus" />}
    disabled={!active || loading || failed || endpoint.pool?.enabled === false}
    onClick={event => open({ kind: 'register', endpoint, keepEndpoint: true }, event.currentTarget)}>{t('endpointManualModel')}</Button>}
    footer={(cursors.length > 0 || page?.next) && <div className="paging-actions">
      <Button className="button secondary" disabled={reading || !cursors.length} onClick={() => setCursors(cursors.slice(0, -1))}>{t('previousPage')}</Button>
      <Button className="button secondary" disabled={reading || !page?.next} onClick={() => { if (page?.next) setCursors([...cursors, page.next]) }}>{t('nextPage')}</Button>
    </div>}>
    <div aria-busy={reading}>
      {failed ? <ListMessage status={false}><Callout>{t('endpointModelReadFailed')}</Callout><Button className="button secondary connection-retry" onClick={() => refresh(count => count + 1)}>{t('retry')}</Button></ListMessage>
        : rows.length ? <ul className="connection-models">{rows.map(binding => <li key={binding.id}>
          <div className="connection-model-summary">
            <RecordLabel title={binding.model.name} detail={binding.model.provider_model_id} />
            <small>{t(operationLabels[binding.operation])}</small>
          </div>
          <div className="connection-model-actions">
            <StatusBadge tone={binding.state === 'configured' ? 'neutral' : 'attention'}>{t(bindingLabels[binding.state])}</StatusBadge>
            <Button className="button secondary" disabled={reading || loading} aria-label={t('configureModelRoute', {
              name: `${binding.model.name} · ${t(operationLabels[binding.operation])}`,
            })} onClick={event => open({ kind: 'bindings', model: binding.model, record: binding }, event.currentTarget)}>{t('bindingEdit')}</Button>
          </div>
        </li>)}</ul> : <ListMessage>{t(reading ? 'linksLoading' : 'endpointModelsEmpty')}</ListMessage>}
    </div>
    {active && editor && <ModelConfigDialog editor={editor} snapshot={snapshot} change={change} close={close} denied={onDenied}
      complete={id => {
        toast('modelSaved')
        if (editor.kind === 'register') { setRegistered(id); setCursors([]) }
        close(true)
      }} />}
  </DataSurface>
}
