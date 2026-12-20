import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Button, Checkbox, TextInput } from '@mantine/core'
import { Link, useBeforeUnload, useBlocker } from 'react-router'
import { useTranslation } from 'react-i18next'
import { useAttempt } from '../identity/Entry'
import { identity, IdentityError, modelOperations, type Binding, type BindingValues, type Endpoint, type ModelAdapter,
  type ModelConfigChange, type PoolCursor, type RegisteredModel, type Snapshot, type TeiInspection } from '../identity/api'
import { fieldSize, textClasses, WorkbenchSelect } from '../shared/controls'
import type { Message } from '../shared/locale'
import { WorkbenchDialog } from '../shared/overlays'
import { Callout } from '../shared/ui'
import { adapterLabels, operationLabels, parseSettings, settingDraft, settingsFields } from './ModelSettings'
import './endpoints.css'

export type ModelEditor = { kind: 'models'; record: RegisteredModel; revisionSuggestion?: string }
  | { kind: 'register'; record?: never; endpoint?: Binding['endpoint']; providerId?: string; keepEndpoint?: boolean; inspection?: TeiInspection }
  | { kind: 'bindings'; model: Pick<RegisteredModel, 'id' | 'version' | 'name' | 'model_revision'>; record?: Binding; endpoint?: Binding['endpoint']; adapterSuggestion?: string; dimensionSuggestion?: number }

type Choice = { id: string; name: string }
type ReadChoices<T, C> = (at: C | undefined, signal: AbortSignal) => Promise<{ items: T[]; next: C | null }>
function ReferenceSelect<T extends Choice, C>({ label, selected, select, read, disabled, error, empty, eligible, caption, denied, autofocus, emptyHint }: {
  label: Message; selected: T | null; select: (value: T | null) => void; read: ReadChoices<T, C>; disabled: boolean;
  error?: string; empty?: Message; emptyHint?: ReactNode; autofocus?: boolean; eligible?: (value: T) => boolean; caption?: (value: T) => string; denied: () => void
}) {
  const { t } = useTranslation()
  const [history, setHistory] = useState<C[]>([])
  const [page, setPage] = useState<{ items: T[]; next: C | null }>()
  const [failed, setFailed] = useState(false)
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    void read(history.at(-1), controller.signal).then((value) => {
      if (!controller.signal.aborted) setPage(value)
    }).catch((e: unknown) => {
      if (controller.signal.aborted) return
      if (e instanceof IdentityError && (e.kind === 'denied' || e.kind === 'unauthenticated')) denied()
      else setFailed(true)
    })
    return () => controller.abort()
  }, [history, read, retry, denied])
  const choices = page?.items ?? []
  const available = selected && !choices.some((item) => item.id === selected.id) ? [selected, ...choices] : choices
  const display = (item: T) => [eligible && !eligible(item) ? t('modelChoiceUnavailable', { name: item.name }) : item.name,
    caption?.(item)].filter(Boolean).join(' · ')
  const labels = available.map(display)
  const options = available.map((item, index) => ({ value: item.id,
    label: labels.indexOf(labels[index]) === labels.lastIndexOf(labels[index]) ? labels[index] : `${labels[index]} · ${item.id.slice(0, 8)}`,
    disabled: !!eligible && !eligible(item) }))
  function go(to: C[]) { setPage(undefined); setFailed(false); setHistory(to) }
  return <div>
    <WorkbenchSelect inDialog label={t(label)} required={!empty} value={selected?.id ?? (empty ? '-' : null)} error={error}
      data={empty ? [{ value: '-', label: t(empty) }, ...options] : options}
      renderOption={({ option }) => <span className="model-reference-option">{option.label}</span>}
      data-autofocus={autofocus || undefined} disabled={disabled || !page} placeholder={t(!page ? 'linksLoading' : 'modelChoose')}
      onChange={(value) => select(available.find((item) => item.id === value) ?? null)} />
    {failed ? <div className="pools-controls"><span role="alert">{t('modelChoicesFailed')}</span>
      <Button className="button secondary" type="button" disabled={disabled} onClick={() => { setFailed(false); setRetry(retry + 1) }}>{t('retry')}</Button></div>
      : page && <>
        {!history.length && !page.next && !options.some((item) => !item.disabled) && emptyHint
          ? emptyHint : !options.length && <span className="field-description">{t('modelNoChoices')}</span>}
        {(!!history.length || page.next !== null) && <div className="pools-controls" aria-label={t(label)} role="group">
          <Button className="button secondary" type="button" disabled={disabled || !history.length} onClick={() => go(history.slice(0, -1))}>{t('previousPage')}</Button>
          <Button className="button secondary" type="button" disabled={disabled || page.next === null} onClick={() => { if (page.next !== null) go([...history, page.next]) }}>{t('nextPage')}</Button>
        </div>}
      </>}
  </div>
}

export function ModelConfigDialog({ editor, snapshot, change, close, complete, denied }: {
  editor: ModelEditor; snapshot: Snapshot; change: (command: ModelConfigChange) => Promise<string>;
  close: (reload: boolean) => void; complete: (id: string) => void; denied: () => void
}) {
  const { t } = useTranslation()
  const { kind, record } = editor
  const model = kind === 'models' ? editor.record : undefined
  const binding = kind === 'bindings' ? editor.record : undefined
  const target = kind === 'bindings' ? editor.model.name : model?.name
  const suggestion = kind === 'register' ? editor.providerId : undefined
  const suggestedName = suggestion && Array.from(suggestion).length <= 128 && Array.from(suggestion.normalize('NFC')).length <= 128 ? suggestion : ''
  const [name, setName] = useState(model?.name ?? suggestedName)
  const [provider, setProvider] = useState(model?.provider_model_id ?? suggestion ?? '')
  const report = kind === 'register' ? editor.inspection : undefined
  const [modelRevision, setModelRevision] = useState(model?.model_revision ?? (kind === 'models' ? editor.revisionSuggestion : report?.model_revision) ?? '')
  const [pool, setPool] = useState<(NonNullable<Endpoint['pool']> & { concurrency_cap?: number }) | null>(binding?.pool ?? null)
  const [capacityOpen, setCapacityOpen] = useState(!!binding?.pool || binding?.state === 'capacity-review')
  const [route, setRoute] = useState<Binding['endpoint'] | null>(binding?.endpoint ?? (kind === 'models' ? null : editor.endpoint ?? null))
  const [operation, setOperation] = useState(binding?.operation ?? report?.operation ?? 'chat')
  const [adapterKey, setAdapterKey] = useState(kind === 'bindings' && editor.adapterSuggestion ? editor.adapterSuggestion : binding ? `${binding.adapter_id}@${binding.adapter_version}`
    : report?.operation === 'rerank' ? 'tei-native-rerank@1' : report?.operation === 'learned_sparse_embedding' ? 'tei-embed-sparse@1' : '')
  const [adapters, setAdapters] = useState<ModelAdapter[]>()
  const [catalogFailed, setCatalogFailed] = useState(false)
  const [catalogRetry, setCatalogRetry] = useState(0)
  const [settings, setSettings] = useState(() => {
    const draft = settingDraft(operation, binding)
    if (kind === 'bindings' && editor.dimensionSuggestion && operation === 'dense_embedding' && draft.dimension === '')
      draft.dimension = String(editor.dimensionSuggestion)
    return draft
  })
  const nameFromSuggestion = useRef(!!suggestedName && kind === 'register')
  const revisionFromReport = useRef(kind === 'models' ? !!editor.revisionSuggestion && !model?.model_revision : !!report?.model_revision)
  const dimensionFromSample = useRef(kind === 'bindings' && !!editor.dimensionSuggestion && binding?.settings.space !== undefined
    && typeof binding.settings.space === 'object' && binding.settings.space?.dimension == null)
  const adapterFromReport = useRef(kind === 'bindings' && !!editor.adapterSuggestion)
  const [dirty, setDirty] = useState(kind === 'models' && !!editor.revisionSuggestion || kind === 'bindings' && (!!editor.adapterSuggestion || !!editor.dimensionSuggestion))
  const [discard, setDiscard] = useState(false)
  const [errors, setErrors] = useState<Record<string, Message>>({})
  const [terminal, setTerminal] = useState<Message>()
  const attempt = useAttempt()
  const alive = useRef(false)
  const blocked = useBlocker(({ currentLocation, nextLocation }) => (dirty || attempt.busy) &&
    (currentLocation.pathname !== nextLocation.pathname || currentLocation.search !== nextLocation.search))
  const decided = blocked.state === 'blocked' || discard
  const locked = decided || attempt.busy || !!terminal
  const finish = useRef(complete)
  useEffect(() => { alive.current = true; return () => { alive.current = false } }, [])
  useEffect(() => { finish.current = (id) => { if (blocked.state === 'blocked') blocked.reset(); complete(id) } }, [blocked, complete])
  useBeforeUnload((event) => { if (dirty || attempt.busy) { event.preventDefault(); event.returnValue = '' } })
  const csrf = snapshot.csrf
  const [readRefs] = useState(() => ({
    pool: async (cursor: PoolCursor | undefined, signal: AbortSignal) => {
      const page = await identity.pools(cursor, csrf, signal)
      return { items: page.pools, next: page.next }
    },
    endpoint: async (cursor: string | undefined, signal: AbortSignal) => {
      const page = await identity.endpoints(cursor ?? '', csrf, signal)
      return { items: page.endpoints, next: page.next }
    },
  }))
  useEffect(() => {
    if (kind === 'models') return
    const controller = new AbortController()
    void identity.modelAdapters(csrf, controller.signal).then((value) => {
      if (!controller.signal.aborted) setAdapters(value)
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return
      if (error instanceof IdentityError && (error.kind === 'denied' || error.kind === 'unauthenticated')) denied()
      else setCatalogFailed(true)
    })
    return () => controller.abort()
  }, [kind, csrf, denied, catalogRetry])
  const protocolChoices = adapters?.filter((a) => a.operation === operation && !!route && a.auth_modes.includes(route.auth)) ?? []
  const keyOf = (adapter: ModelAdapter) => `${adapter.id}@${adapter.version}`
  // Suggest only a unique auth-compatible contract, never declare capabilities.
  const recommendation = !adapterKey && protocolChoices.length === 1 ? protocolChoices[0] : undefined
  const adapter = protocolChoices.find((item) => keyOf(item) === adapterKey) ?? recommendation
  const mark = (field: string) => { setDirty(true); setErrors((state) => ({ ...state, [field]: undefined } as Record<string, Message>)); attempt.setFailure(undefined) }
  const edit = (field: string, value: string | boolean) => { if (['dimension', 'query_prefix', 'send_dimensions'].includes(field)) {
    if (field !== 'dimension' && dimensionFromSample.current) setSettings((state) => ({ ...state, dimension: '' }))
    dimensionFromSample.current = false
  }; mark(field); setSettings((state) => ({ ...state, [field]: value })) }
  function clearInferredRouteValues() {
    if (dimensionFromSample.current) { setSettings((state) => ({ ...state, dimension: '' })); dimensionFromSample.current = false }
    if (adapterFromReport.current) { setAdapterKey(''); adapterFromReport.current = false }
  }
  function clearInferredRevision() {
    if (revisionFromReport.current) { setModelRevision(''); revisionFromReport.current = false }
  }
  const finishLabel = kind === 'register' ? 'modelCreate' : 'bindingAdd'
  const title = record ? kind === 'models' ? 'modelEdit' : 'bindingEdit' : finishLabel
  const embedding = operation === 'dense_embedding' || operation === 'learned_sparse_embedding'
  const showVersion = kind === 'register' ? embedding : kind === 'models' && (model?.has_embeddings || !!model?.model_revision)
  const invalidText = /[\p{Cc}\p{Cs}\p{Zl}\p{Zp}\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]/u
  const validIdentity = (value: string) => !!value && value === value.trim() && Array.from(value).length <= 256 && !invalidText.test(value)
  const validName = !!name.trim() && Array.from(name).length <= 128 && !invalidText.test(name)
  const canSaveUnchanged = binding?.state === 'capacity-review'
  function cancel() {
    if (attempt.busy) return
    if (blocked.state === 'blocked') blocked.reset()
    else if (discard) setDiscard(false)
    else if (dirty && !terminal) setDiscard(true)
    else close(!!terminal)
  }
  const settingsGrid = <div className="endpoint-field-grid">
    {settingsFields[operation].map(({ key, label, choices, optional, initial, max }) => {
      const error = errors[key] && t(errors[key])
      if (typeof initial === 'boolean') return <Checkbox key={key} label={t(label)} checked={settings[key] === true}
        disabled={locked} onChange={(event) => edit(key, event.currentTarget.checked)} />
      if (choices) return <WorkbenchSelect inDialog key={key} label={t(label)} value={String(settings[key]) || null} required={!optional} disabled={locked} error={error}
        onChange={(value) => edit(key, value ?? '')} data={choices.map(([value, message]) => ({ value, label: t(message) }))} />
      return <TextInput key={key} label={t(label)} value={String(settings[key])} classNames={textClasses} size={fieldSize}
        required={!optional && initial !== ''} inputMode={max ? 'numeric' : undefined} disabled={locked} error={error}
        onChange={(event) => edit(key, event.currentTarget.value)} />
    })}
  </div>
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (locked || record && !dirty && !canSaveUnchanged) return
    const fields: Record<string, Message> = {}
    let command: ModelConfigChange | undefined
    const display = name.trim() || provider
    const registration = { name: display, provider_model_id: provider,
      model_revision: kind === 'models' || embedding ? modelRevision || null : null }
    if (kind !== 'bindings') {
      if ((kind === 'models' || name.trim()) && !validName || !name.trim() && Array.from(display).length > 128) fields.name = 'invalidPoolName'
      if (!validIdentity(provider)) fields.provider = 'modelExactIdInvalid'
      if (registration.model_revision && !validIdentity(registration.model_revision)) fields.revision = 'modelExactIdInvalid'
    }
    if (kind === 'models') command = { kind, editing: editor.record, values: registration }
    else {
      if (!route || route.pool?.enabled === false) fields.endpoint = 'bindingChooseEndpoint'
      if (pool && !pool.enabled) fields.pool = 'modelPoolUnavailable'
      if (!adapter) fields.adapter = 'bindingChooseAdapter'
      const values = parseSettings(operation, settings, fields)
      if (adapter?.id === 'tei-native-rerank' && settings.max_tokens_per_doc) fields.max_tokens_per_doc = 'bindingNativeRerankNoDocLimit'
      if (adapter && route) {
        const connection: BindingValues = { endpoint_id: route.id, pool_id: pool?.id ?? '', operation,
          adapter_id: adapter.id, adapter_version: adapter.version, path: adapter.path, settings: values }
        command = kind === 'register' ? { kind, values: { ...registration, ...connection } }
          : { kind, model: editor.model, editing: binding, values: connection }
      }
    }
    setErrors(fields)
    if (Object.keys(fields).length || !command) {
      const form = event.currentTarget
      requestAnimationFrame(() => {
        const invalid = form.querySelector<HTMLElement>('[aria-invalid="true"]')
        const advanced = invalid?.closest<HTMLDetailsElement>('[data-embedding-settings]')
        if (advanced) advanced.open = true
        invalid?.focus()
      })
      return
    }
    const desired = command
    await attempt.run(async () => {
      const id = await change(desired)
      if (alive.current) finish.current(id)
    }, (error) => {
      if (!alive.current) return
      if (error.kind === 'denied' || error.kind === 'unauthenticated') denied()
      else if (error.kind === 'model-config-changed' || error.kind === 'missing') setTerminal('modelConfigChanged')
      else if (error.kind === 'unavailable') setTerminal('modelUnconfirmed')
      else if (error.kind === 'binding-pool-unavailable') setErrors({ pool: 'modelPoolUnavailable' })
      else if (error.kind === 'binding-reference-unavailable') attempt.setFailure({ key: 'bindingReferenceUnavailable' })
      else if (error.kind === 'binding-incompatible') setErrors({ adapter: 'bindingIncompatible' })
      else attempt.setFailure({ key: 'modelFieldInvalid' })
    })
  }
  return <WorkbenchDialog opened title={target ? `${t(title)}: ${target}` : t(title)} onClose={cancel} busy={attempt.busy} returnFocus={false}>
    <form method="post" className="pools-form endpoint-form" aria-busy={attempt.busy} noValidate onSubmit={(event) => { void submit(event) }}>
      <div className="pools-form endpoint-form-fields">
        <p className="pool-reference">{t('modelSaveOnly')}</p>
        {kind !== 'models' && <>
          <ReferenceSelect<Binding['endpoint'], string> label="bindingEndpoint" selected={route} select={(value) => {
            mark('endpoint'); clearInferredRouteValues(); clearInferredRevision(); setRoute(value)
            if (!binding) setAdapterKey('')
          }} read={readRefs.endpoint} caption={(value) => value.base_url} autofocus={!route} disabled={locked || kind === 'register' && editor.keepEndpoint === true}
            emptyHint={<p className="field-description">{t('modelNoEligibleEndpoint')} <Link to="/admin/model-services/endpoints">{t('endpoints')}</Link></p>}
            eligible={(value) => value.pool?.enabled !== false} error={errors.endpoint && t(errors.endpoint)} denied={denied} />
          {kind === 'register' && !route && <p className="field-description">{t('modelChooseEndpointFirst')}</p>}
        </>}
        {(kind === 'models' || kind === 'register' && route) && <>
          <TextInput name="provider_model_id" label={t('modelExactId')} description={t('modelExactIdHelp')} classNames={textClasses} size={fieldSize}
            value={provider} disabled={locked} required data-autofocus={kind === 'models' || kind === 'register' && !!editor.endpoint ? true : undefined}
            error={errors.provider && t(errors.provider)} onChange={(event) => { mark('provider'); clearInferredRevision()
              if (nameFromSuggestion.current) { setName(''); nameFromSuggestion.current = false }
              setProvider(event.currentTarget.value) }} />
          <TextInput name="name" label={t('modelName')} description={kind === 'register' ? t('modelNameDefault') : undefined}
            classNames={textClasses} size={fieldSize} value={name} placeholder={kind === 'register' ? provider : undefined} disabled={locked} required={kind === 'models'}
            error={errors.name && t(errors.name)} onChange={(event) => { mark('name'); nameFromSuggestion.current = false; setName(event.currentTarget.value) }} />
          {kind === 'models' && showVersion && <TextInput name="model_revision" label={t('modelSemanticRevision')} description={t('modelSemanticRevisionHelp')}
            classNames={textClasses} size={fieldSize} value={modelRevision} disabled={locked}
            error={errors.revision && t(errors.revision)} onChange={(event) => { mark('revision'); revisionFromReport.current = false; setModelRevision(event.currentTarget.value) }} />}
        </>}
        {kind !== 'models' && route && <>
          <WorkbenchSelect inDialog required label={t('bindingOperation')} value={operation} disabled={locked}
            data={modelOperations.map((value) => ({ value, label: t(operationLabels[value]) }))}
            onChange={(value) => {
              const next = modelOperations.find((op) => op === value)
              if (next && next !== operation) { mark('operation'); clearInferredRouteValues(); clearInferredRevision(); setErrors({}); setOperation(next); setAdapterKey(''); setSettings(settingDraft(next, binding)) }
            }} />
          <fieldset className="endpoint-fields"><legend>{t('bindingProtocol')}</legend>
            <WorkbenchSelect inDialog required label={t('bindingAdapter')} value={adapter ? keyOf(adapter) : null} disabled={locked || !adapters}
              placeholder={t(adapters ? 'modelChoose' : 'linksLoading')} error={errors.adapter && t(errors.adapter)}
              data={protocolChoices.map((a) => ({ value: keyOf(a), label: `${adapterLabels[a.id] ?? a.id} · v${a.version}` }))}
              onChange={(value) => { mark('adapter'); clearInferredRouteValues(); setAdapterKey(value ?? '') }} />
            {catalogFailed && <div className="pools-controls"><span role="alert">{t('modelChoicesFailed')}</span>
              <Button className="button secondary" disabled={locked} type="button" onClick={() => { setCatalogFailed(false); setCatalogRetry(catalogRetry + 1) }}>{t('retry')}</Button></div>}
            {adapters && !protocolChoices.length && <Callout>{t('bindingIncompatible')}</Callout>}
            {recommendation && <p className="field-description">{t('modelProtocolSuggested')}</p>}
            {adapter && <details className="registry-technical"><summary>{t('registryTechnical')}</summary>
              <p>{t('bindingPath')}: <code>{adapter.path}</code><br />
                {t('bindingConfiguredUrl')}: <code>{route.base_url}/{adapter.path}</code></p></details>}
          </fieldset>
          <fieldset className="endpoint-fields"><legend>{t('bindingSettings')}</legend>
            {operation === 'chat' && <p className="field-description">{t('bindingDeclarationHelp')}</p>}
            {operation === 'learned_sparse_embedding' && <p className="field-description">{t('bindingSparseHelp')}</p>}
            {embedding ? <>
              <p className="field-description">{t('bindingEmbeddingDraftHelp')}</p>
              <details className="registry-technical" data-embedding-settings><summary>{t('bindingEmbeddingAdvanced')}</summary>
            {kind === 'register' && showVersion && <TextInput name="model_revision" label={t('modelSemanticRevision')} description={t('modelSemanticRevisionHelp')}
              classNames={textClasses} size={fieldSize} value={modelRevision} disabled={locked}
              error={errors.revision && t(errors.revision)} onChange={(event) => { mark('revision'); revisionFromReport.current = false; setModelRevision(event.currentTarget.value) }} />}
            {kind === 'bindings' && embedding && !editor.model.model_revision && <p className="field-description">{t('modelEmbeddingVersionUnknown')}</p>}
                {settingsGrid}
              </details>
            </> : settingsGrid}
          </fieldset>
          <div className="pools-form">
            {binding?.state === 'capacity-review' && <Callout>{t('bindingCapacityReview')}</Callout>}
            <div><Button className="button secondary" type="button" disabled={locked} aria-expanded={capacityOpen}
              aria-controls="model-capacity-settings" onClick={() => setCapacityOpen((value) => !value)}>{t('bindingAdvancedCapacity')}</Button></div>
            <div id="model-capacity-settings" hidden={!capacityOpen}>
              {capacityOpen && <>
                <p className="field-description">{t('bindingPoolHelp')}</p>
                <ReferenceSelect<NonNullable<typeof pool>, PoolCursor> label="bindingPool" selected={pool} select={(value) => { mark('pool'); setPool(value) }}
                  read={readRefs.pool} empty="bindingInheritCapacity" caption={(value) => value.concurrency_cap === undefined ? '' : t('modelChoiceCap', { cap: value.concurrency_cap })}
                  eligible={(value) => value.enabled} disabled={locked} error={errors.pool && t(errors.pool)} denied={denied} />
              </>}
            </div>
          </div>
        </>}
      </div>
      {terminal && <Callout>{t(terminal)}</Callout>}
      {attempt.failure && <Callout>{t(attempt.failure.key, { seconds: attempt.failure.seconds })}</Callout>}
      {decided && <Callout kind="notice">{t(attempt.busy ? 'waitForSave' : 'modelDiscard')}</Callout>}
      <div className="form-actions">
        <Button className="button secondary" type="button" disabled={attempt.busy} onClick={cancel}>
          {t(decided ? 'stay' : terminal ? 'closeRefreshPool' : 'cancel')}
        </Button>
        {decided ? <Button className="button secondary" type="button" disabled={attempt.busy} onClick={() => {
          if (blocked.state === 'blocked') blocked.proceed()
          close(!!terminal)
        }}>{t('discard')}</Button> : !terminal && <Button className="button primary" type="submit"
          disabled={attempt.busy || attempt.backoff || !!record && !dirty && !canSaveUnchanged || kind !== 'models' && (!route || !adapters)}>
          {t(attempt.busy ? 'adminSubmitting' : record ? 'modelSave' : finishLabel)}
        </Button>}
      </div>
    </form>
  </WorkbenchDialog>
}
