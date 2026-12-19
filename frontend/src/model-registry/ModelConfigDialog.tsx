import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Button, Checkbox, TextInput } from '@mantine/core'
import { useBeforeUnload, useBlocker } from 'react-router'
import { useTranslation } from 'react-i18next'
import { useAttempt } from '../identity/Entry'
import { identity, IdentityError, modelOperations, type Binding, type Deployment, type Endpoint, type ModelAdapter,
  type ModelConfigChange, type PoolCursor, type RegisteredModel, type Snapshot } from '../identity/api'
import { fieldSize, textClasses, WorkbenchSelect } from '../shared/controls'
import type { Message } from '../shared/locale'
import { WorkbenchDialog } from '../shared/overlays'
import { Callout } from '../shared/ui'
import { adapterLabels, operationLabels, parseSettings, settingDraft, settingsFields } from './ModelSettings'
import './endpoints.css'

export type ModelEditor = { kind: 'models'; record?: RegisteredModel }
  | { kind: 'deployments'; record?: Deployment }
  | { kind: 'bindings'; model: RegisteredModel; record?: Binding }

type Choice = { id: string; name: string }
type ReadChoices<T, C> = (at: C | undefined, signal: AbortSignal) => Promise<{ items: T[]; next: C | null }>
function ReferenceSelect<T extends Choice, C>({ label, selected, select, read, disabled, error, empty, eligible, caption, denied }: {
  label: Message; selected: T | null; select: (value: T | null) => void; read: ReadChoices<T, C>; disabled: boolean;
  error?: string; empty?: boolean; eligible?: (value: T) => boolean; caption?: (value: T) => string; denied: () => void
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
  const options = available.map((item) => ({ value: item.id, label: `${eligible && !eligible(item)
    ? t('modelChoiceUnavailable', { name: item.name }) : item.name} · ${caption ? `${caption(item)} · ` : ''}${item.id}`,
    disabled: !!eligible && !eligible(item) }))
  function go(to: C[]) { setPage(undefined); setFailed(false); setHistory(to) }
  return <div>
    <WorkbenchSelect inDialog label={t(label)} required={!empty} value={selected?.id ?? (empty ? '-' : null)} error={error}
      data={empty ? [{ value: '-', label: t('endpointNoPool') }, ...options] : options}
      renderOption={({ option }) => <span className="model-reference-option">{option.label}</span>}
      disabled={disabled || !page} placeholder={t(!page ? 'linksLoading' : 'modelChoose')}
      onChange={(value) => select(available.find((item) => item.id === value) ?? null)} />
    {selected && <p className="pool-reference">{t(label)}: <bdi>{selected.name}</bdi>{caption && <> · <bdi>{caption(selected)}</bdi></>} · <code>{selected.id}</code></p>}
    {failed ? <div className="pools-controls"><span role="alert">{t('modelChoicesFailed')}</span>
      <Button className="button secondary" type="button" disabled={disabled} onClick={() => { setFailed(false); setRetry(retry + 1) }}>{t('retry')}</Button></div>
      : page && <>
        {!options.length && <span className="field-description">{t('modelNoChoices')}</span>}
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
  const deployment = kind === 'deployments' ? editor.record : undefined
  const binding = kind === 'bindings' ? editor.record : undefined
  const target = kind === 'bindings' ? editor.model.name : model?.name ?? deployment?.name
  const [name, setName] = useState(model?.name ?? deployment?.name ?? '')
  const [provider, setProvider] = useState(model?.provider_model_id ?? '')
  const [modelRevision, setModelRevision] = useState(model?.model_revision ?? '')
  const [cap, setCap] = useState(String(deployment?.concurrency_cap ?? ''))
  const [enabled, setEnabled] = useState(deployment?.enabled ?? true)
  const [pool, setPool] = useState<(NonNullable<Endpoint['pool']> & { concurrency_cap?: number }) | null>(deployment?.pool ?? null)
  const [route, setRoute] = useState<Binding['endpoint'] | null>(binding?.endpoint ?? null)
  const [serving, setServing] = useState<Binding['deployment'] | null>(binding?.deployment ?? null)
  const [operation, setOperation] = useState(binding?.operation ?? 'chat')
  const [adapterKey, setAdapterKey] = useState(binding ? `${binding.adapter_id}@${binding.adapter_version}` : '')
  const [adapters, setAdapters] = useState<ModelAdapter[]>()
  const [catalogFailed, setCatalogFailed] = useState(false)
  const [catalogRetry, setCatalogRetry] = useState(0)
  const [settings, setSettings] = useState(() => settingDraft(operation, binding))
  const [dirty, setDirty] = useState(false)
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
    deployment: (cursor: string | undefined, signal: AbortSignal) => identity.modelConfig('deployments', cursor ?? '', csrf, signal),
  }))
  useEffect(() => {
    if (kind !== 'bindings') return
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
  const protocolChoices = adapters?.filter((a) => a.operation === operation && (!route || a.auth_modes.includes(route.auth))) ?? []
  const keyOf = (adapter: ModelAdapter) => `${adapter.id}@${adapter.version}`
  // Recommend a chat contract, but never declare vision/tools or change a saved selection silently.
  const recommendation = !binding && !adapterKey && protocolChoices.length ? protocolChoices[0] : undefined
  const adapter = protocolChoices.find((item) => keyOf(item) === adapterKey) ?? recommendation
  const mark = (field: string) => { setDirty(true); setErrors((state) => ({ ...state, [field]: undefined } as Record<string, Message>)); attempt.setFailure(undefined) }
  const edit = (field: string, value: string | boolean) => { mark(field); setSettings((state) => ({ ...state, [field]: value })) }
  const finishLabel = kind === 'models' ? 'modelCreate' : kind === 'deployments' ? 'deploymentCreate' : 'bindingAdd'
  const title = record ? kind === 'models' ? 'modelEdit' : kind === 'deployments' ? 'deploymentEdit' : 'bindingEdit' : finishLabel
  const invalidText = /[\p{Cc}\p{Cs}\p{Zl}\p{Zp}\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]/u
  const validIdentity = (value: string) => !!value && value === value.trim() && Array.from(value).length <= 256 && !invalidText.test(value)
  const validName = !!name.trim() && Array.from(name).length <= 128 && !invalidText.test(name)
  const poolReady = !pool || pool.enabled
  function cancel() {
    if (attempt.busy) return
    if (blocked.state === 'blocked') blocked.reset()
    else if (discard) setDiscard(false)
    else if (dirty && !terminal) setDiscard(true)
    else close(!!terminal)
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (locked || record && !dirty) return
    const fields: Record<string, Message> = {}
    let command: ModelConfigChange | undefined
    if (kind === 'bindings') {
      if (!route || route.pool?.enabled === false) fields.endpoint = 'bindingChooseEndpoint'
      if (!serving || !serving.enabled || serving.pool?.enabled === false) fields.deployment = 'bindingChooseDeployment'
      if (!adapter) fields.adapter = 'bindingChooseAdapter'
      const values = parseSettings(operation, settings, fields)
      if (adapter && route && serving) command = { kind, model: editor.model, editing: binding, values: {
        endpoint_id: route.id, deployment_id: serving.id, operation, adapter_id: adapter.id, adapter_version: adapter.version, path: adapter.path, settings: values,
      } }
    } else {
      if (!validName) fields.name = 'invalidPoolName'
      if (kind === 'models') {
        if (!validIdentity(provider)) fields.provider = 'modelExactIdInvalid'
        if (modelRevision && !validIdentity(modelRevision)) fields.revision = 'modelExactIdInvalid'
        command = { kind, editing: model, values: { name, provider_model_id: provider, model_revision: modelRevision || null } }
      } else {
        if (!/^[0-9]+$/.test(cap) || Number(cap) < 1 || Number(cap) > 2147483647) fields.cap = 'invalidPoolCap'
        if (!poolReady) fields.pool = 'modelPoolUnavailable'
        command = { kind, editing: deployment, values: { name, concurrency_cap: Number(cap), enabled, pool_id: pool?.id ?? '' } }
      }
    }
    setErrors(fields)
    if (Object.keys(fields).length || !command) {
      const form = event.currentTarget
      requestAnimationFrame(() => { form.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus() })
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
      else if (error.kind === 'deployment-pool-unavailable') setErrors({ pool: 'modelPoolUnavailable' })
      else if (error.kind === 'binding-reference-unavailable') attempt.setFailure({ key: 'bindingReferenceUnavailable' })
      else if (error.kind === 'binding-incompatible') setErrors({ adapter: 'bindingIncompatible' })
      else if (error.kind === 'model-revision-required') attempt.setFailure({ key: 'modelRevisionRequired' })
      else attempt.setFailure({ key: 'modelFieldInvalid' })
    })
  }
  const requireRevision = kind === 'bindings' && !editor.model.model_revision && operation.includes('embedding')
  return <WorkbenchDialog opened title={target ? `${t(title)}: ${target}` : t(title)} onClose={cancel} busy={attempt.busy} returnFocus={false}>
    <form method="post" className="pools-form endpoint-form" aria-busy={attempt.busy} noValidate onSubmit={(event) => { void submit(event) }}>
      <div className="pools-form endpoint-form-fields">
        <p className="pool-reference">{t('modelSaveOnly')}</p>
        {kind !== 'bindings' && <TextInput name="name" label={t(kind === 'models' ? 'modelName' : 'deploymentName')}
          classNames={textClasses} size={fieldSize} value={name} disabled={locked} required data-autofocus
          error={errors.name && t(errors.name)} onChange={(event) => { mark('name'); setName(event.currentTarget.value) }} />}
        {kind === 'models' && <>
          <TextInput name="provider_model_id" label={t('modelExactId')} description={t('modelExactIdHelp')} classNames={textClasses} size={fieldSize}
            value={provider} disabled={locked} required error={errors.provider && t(errors.provider)} onChange={(event) => { mark('provider'); setProvider(event.currentTarget.value) }} />
          <TextInput name="model_revision" label={t('modelSemanticRevision')} description={t('modelSemanticRevisionHelp')} classNames={textClasses} size={fieldSize}
            value={modelRevision} disabled={locked} error={errors.revision && t(errors.revision)} onChange={(event) => { mark('revision'); setModelRevision(event.currentTarget.value) }} />
        </>}
        {kind === 'deployments' && <>
          <TextInput name="cap" label={t('poolCap')} description={t('deploymentCapHelp')} classNames={textClasses} size={fieldSize} inputMode="numeric"
            value={cap} disabled={locked} required error={errors.cap && t(errors.cap)} onChange={(event) => { mark('cap'); setCap(event.currentTarget.value) }} />
          <ReferenceSelect<NonNullable<typeof pool>, PoolCursor> label="deploymentPool" selected={pool} select={(value) => { mark('pool'); setPool(value) }}
            read={readRefs.pool} empty caption={(value) => value.concurrency_cap === undefined ? t('deploymentPool') : t('modelChoiceCap', { cap: value.concurrency_cap })} eligible={(value) => value.enabled} disabled={locked} error={errors.pool && t(errors.pool)} denied={denied} />
          <Checkbox checked={enabled} disabled={locked} label={t('deploymentEnabled')} description={t('deploymentEnabledHelp')}
            onChange={(event) => { mark('enabled'); setEnabled(event.currentTarget.checked) }} />
        </>}
        {kind === 'bindings' && <>
          <WorkbenchSelect inDialog required label={t('bindingOperation')} value={operation} disabled={locked} data-autofocus
            data={modelOperations.map((value) => ({ value, label: t(operationLabels[value]) }))}
            onChange={(value) => {
              const next = modelOperations.find((op) => op === value)
              if (next && next !== operation) { mark('operation'); setErrors({}); setOperation(next); setAdapterKey(''); setSettings(settingDraft(next, binding)) }
            }} />
          <fieldset className="endpoint-fields"><legend>{t('bindingRouteCapacity')}</legend>
            <ReferenceSelect<Binding['endpoint'], string> label="bindingEndpoint" selected={route} select={(value) => { mark('endpoint'); setRoute(value) }}
              read={readRefs.endpoint} caption={(value) => value.base_url} disabled={locked} eligible={(value) => value.pool?.enabled !== false} error={errors.endpoint && t(errors.endpoint)} denied={denied} />
            <ReferenceSelect<Binding['deployment'], string> label="bindingDeployment" selected={serving} select={(value) => { mark('deployment'); setServing(value) }}
              read={readRefs.deployment} caption={(value) => `${t('modelChoiceCap', { cap: value.concurrency_cap })} · ${value.pool?.name ?? t('endpointNoPool')}`} disabled={locked} eligible={(value) => value.enabled && value.pool?.enabled !== false} error={errors.deployment && t(errors.deployment)} denied={denied} />
            <p className="field-description">{t('bindingDeploymentHelp')}</p>
          </fieldset>
          <fieldset className="endpoint-fields"><legend>{t('bindingProtocol')}</legend>
            <WorkbenchSelect inDialog required label={t('bindingAdapter')} value={adapter ? keyOf(adapter) : null} disabled={locked || !adapters}
              placeholder={t(adapters ? 'modelChoose' : 'linksLoading')} error={errors.adapter && t(errors.adapter)}
              data={protocolChoices.map((a) => ({ value: keyOf(a), label: `${adapterLabels[a.id] ?? a.id} · v${a.version}` }))}
              onChange={(value) => { mark('adapter'); setAdapterKey(value ?? '') }} />
            {catalogFailed && <div className="pools-controls"><span role="alert">{t('modelChoicesFailed')}</span>
              <Button className="button secondary" disabled={locked} type="button" onClick={() => { setCatalogFailed(false); setCatalogRetry(catalogRetry + 1) }}>{t('retry')}</Button></div>}
            {adapters && !protocolChoices.length && <Callout>{t('bindingIncompatible')}</Callout>}
            {adapter && <p className="field-description">{t('bindingPath')}: <code>{adapter.path}</code>
              {route && <><br />{t('bindingConfiguredUrl')}: <code>{route.base_url}/{adapter.path}</code></>}</p>}
          </fieldset>
          <fieldset className="endpoint-fields"><legend>{t('bindingSettings')}</legend>
            {operation === 'chat' && <p className="field-description">{t('bindingDeclarationHelp')}</p>}
            {operation === 'learned_sparse_embedding' && <p className="field-description">{t('bindingSparseHelp')}</p>}
            {requireRevision && <Callout>{t('modelRevisionRequired')}</Callout>}
            <div className="endpoint-field-grid">
              {settingsFields[operation].map((field) => {
                const { key, label, choices, optional, initial, max } = field
                const error = errors[key] && t(errors[key])
                if (typeof initial === 'boolean') return <Checkbox key={key} label={t(label)} checked={settings[key] === true}
                  disabled={locked} onChange={(event) => edit(key, event.currentTarget.checked)} />
                if (choices) return <WorkbenchSelect inDialog key={key} label={t(label)} value={String(settings[key]) || null} required disabled={locked} error={error}
                  onChange={(value) => edit(key, value ?? '')} data={choices.map(([value, message]) => ({ value, label: t(message) }))} />
                return <TextInput key={key} label={t(label)} value={String(settings[key])} classNames={textClasses} size={fieldSize}
                  required={!optional && initial !== ''} inputMode={max ? 'numeric' : undefined} disabled={locked} error={error}
                  onChange={(event) => edit(key, event.currentTarget.value)} />
              })}
            </div>
          </fieldset>
        </>}
        {terminal && <Callout>{t(terminal)}</Callout>}
        {attempt.failure && <Callout>{t(attempt.failure.key, { seconds: attempt.failure.seconds })}</Callout>}
      </div>
      {decided && <Callout kind="notice">{t(attempt.busy ? 'waitForSave' : 'modelDiscard')}</Callout>}
      <div className="form-actions">
        <Button className="button secondary" type="button" disabled={attempt.busy} onClick={cancel}>
          {t(decided ? 'stay' : terminal ? 'closeRefreshPool' : 'cancel')}
        </Button>
        {decided ? <Button className="button secondary" type="button" disabled={attempt.busy} onClick={() => {
          if (blocked.state === 'blocked') blocked.proceed()
          close(!!terminal)
        }}>{t('discard')}</Button> : !terminal && <Button className="button primary" type="submit"
          disabled={attempt.busy || attempt.backoff || !!record && !dirty || requireRevision || kind === 'bindings' && !adapters}>
          {t(attempt.busy ? 'adminSubmitting' : record ? 'modelSave' : finishLabel)}
        </Button>}
      </div>
    </form>
  </WorkbenchDialog>
}
