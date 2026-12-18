import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Button, Checkbox, PasswordInput, TextInput } from '@mantine/core'
import { useBeforeUnload, useBlocker } from 'react-router'
import { useTranslation } from 'react-i18next'
import { useSecretForm } from '../identity/AccountEntry'
import { useAttempt } from '../identity/Entry'
import { authModes, identity, IdentityError, type Adapter, type AuthMode, type Endpoint, type EndpointChange,
  type Pool, type PoolCursor, type Snapshot } from '../identity/api'
import { fieldSize, passwordClasses, textClasses, WorkbenchSelect } from '../shared/controls'
import type { Message } from '../shared/locale'
import { WorkbenchDialog } from '../shared/overlays'
import { Callout } from '../shared/ui'

const reference = (item: Pick<Adapter, 'adapter' | 'version'>) => `${item.adapter}@${item.version}`
const authLabel: Record<AuthMode, Message> = { none: 'endpointKeyless', bearer: 'endpointBearer', anthropic_key: 'endpointAnthropic' }
const operationLabel: Record<string, Message> = { chat: 'endpointChat', dense_embedding: 'endpointDense', learned_sparse_embedding: 'endpointSparse', rerank: 'endpointRerank' }
const invalidText = /[\p{Cc}\p{Cs}\p{Zl}\p{Zp}\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]/u

export function EndpointDialog({ endpoint, adapters, snapshot, verify, change, reauthenticate, close, complete }: {
  endpoint?: Endpoint; adapters: Adapter[]; snapshot: Snapshot; verify: () => Promise<void>
  change: (change: EndpointChange) => Promise<void>; reauthenticate: (password: string) => Promise<void>
  close: (reload: boolean) => void; complete: () => void
}) {
  const { t } = useTranslation()
  const [values, setValues] = useState({ name: endpoint?.name ?? '', base_url: endpoint?.base_url ?? '',
    cap: String(endpoint?.concurrency_cap ?? ''), queue: String(endpoint?.queue_ms ?? '30000'),
    transport: String(endpoint?.transport_ms ?? '60000'), rate: String(endpoint?.rate_per_minute ?? ''),
    retries: String(endpoint?.retries ?? '0') })
  const [auth, setAuth] = useState<AuthMode | null>(endpoint?.auth ?? null)
  const [trust, setTrust] = useState<EndpointChange['trust'] | null>(endpoint?.trust ?? null)
  const [routes, setRoutes] = useState(() => endpoint?.operations.map(reference) ?? [])
  const [credential, setCredential] = useState<EndpointChange['credential_action']>('unchanged')
  const [chosenPool, setChosenPool] = useState<Endpoint['pool']>(endpoint?.pool ?? null)
  const [poolHistory, setPoolHistory] = useState<PoolCursor[]>([])
  const [poolPage, setPoolPage] = useState<{ pools: Pool[]; next: PoolCursor | null }>()
  const [poolFailed, setPoolFailed] = useState(false)
  const [poolRevision, setPoolRevision] = useState(0)
  const cursor = poolHistory.at(-1)
  useEffect(() => {
    const controller = new AbortController()
    void identity.pools(cursor, snapshot.csrf, controller.signal).then((page) => {
      if (!controller.signal.aborted) setPoolPage(page)
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return
      setPoolFailed(true)
      if (error instanceof IdentityError && (error.kind === 'denied' || error.kind === 'unauthenticated')) {
        close(false)
        void verify()
      }
    })
    return () => controller.abort()
    // The request is keyed by cursor and session; close is a render-local callback.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cursor, snapshot.csrf, verify, poolRevision])
  const [errors, setErrors] = useState<Partial<Record<string, Message>>>({})
  const [forcedPassword, setForcedPassword] = useState(false)
  const [terminal, setTerminal] = useState<Message>()
  const [discard, setDiscard] = useState(false)
  const attempt = useAttempt()
  const form = useSecretForm()
  const button = useRef<HTMLButtonElement>(null)
  const alive = useRef(false)
  const wasChanged = useRef(false)
  const dirty = wasChanged.current || credential !== 'unchanged'
  const needsPassword = forcedPassword || !snapshot.fresh
  const blocked = useBlocker(({ currentLocation, nextLocation }) => (dirty || attempt.busy) && currentLocation.pathname !== nextLocation.pathname)
  const leaving = blocked.state === 'blocked'
  const decided = leaving || discard
  useBeforeUnload((event) => { if (dirty || attempt.busy) { event.preventDefault(); event.returnValue = '' } })
  useEffect(() => { alive.current = true; return () => { alive.current = false } }, [])
  const finish = useRef(complete)
  useEffect(() => {
    finish.current = () => { if (blocked.state === 'blocked') blocked.reset(); complete() }
  }, [blocked, complete])
  const hadPassword = useRef(needsPassword)
  useEffect(() => {
    if (attempt.busy) return
    if (hadPassword.current && !needsPassword) button.current?.focus()
    if (!hadPassword.current && needsPassword) form.current?.querySelector<HTMLInputElement>('[name=password]')?.focus()
    hadPassword.current = needsPassword
  }, [attempt.busy, needsPassword, form])
  const mark = (field: string) => { wasChanged.current = true; setErrors((previous) => ({ ...previous, [field]: undefined })) }
  function cancel() {
    if (attempt.busy) return
    if (leaving) blocked.reset()
    else if (discard) setDiscard(false)
    else if (dirty && !terminal) setDiscard(true)
    else close(!!terminal)
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (decided || terminal || (endpoint && !dirty)) return
    const element = event.currentTarget
    const secretInput = element.querySelector<HTMLInputElement>('[name=credential-secret]')
    const password = element.querySelector<HTMLInputElement>('[name=password]')
    if (needsPassword) {
      await attempt.run(async () => {
        if (!password) return
        const value = password.value
        password.value = ''
        await reauthenticate(value)
        if (alive.current) setForcedPassword(false)
      }, (error) => {
        if (alive.current && error.kind === 'credentials') { attempt.setFailure({ key: 'currentPasswordRejected' }); password?.focus() }
      })
      return
    }
    const invalid: typeof errors = {}
    if (!values.name.trim() || Array.from(values.name).length > 128 || invalidText.test(values.name)) invalid.name = 'invalidPoolName'
    if (!/^https?:\/\/[^\s\\%?#@]+$/.test(values.base_url) || values.base_url.length > 1024 ||
        trust === 'external' && !values.base_url.startsWith('https://')) invalid.base_url = 'endpointInvalidBase'
    if (!trust) invalid.trust = 'endpointRequired'
    if (!auth) invalid.auth = 'endpointRequired'
    if (!routes.length) invalid.operations = 'endpointOperationsRequired'
    for (const [field, min, max] of [['cap', 1, 2147483647], ['queue', 1, 300000], ['transport', 1, 900000],
      ['rate', 1, 1000000], ['retries', 0, 3]] as const) {
      const value = values[field]
      if (field === 'rate' && !value) continue
      if (!/^\d+$/.test(value) || Number(value) < min || Number(value) > max) invalid[field] = field === 'cap' ? 'invalidPoolCap' : 'endpointInvalidBudget'
    }
    if (auth === 'none' && (credential === 'replace' || endpoint?.credential_configured && credential !== 'remove') ||
        auth && auth !== 'none' && !endpoint?.credential_configured && credential !== 'replace') invalid.credential = 'endpointCredentialConflict'
    if (credential === 'replace' && !/^[!-~]{1,1024}$/.test(secretInput?.value ?? '')) invalid['credential-secret'] = 'endpointInvalidSecret'
    setErrors(invalid)
    if (Object.keys(invalid).length || !trust || !auth) {
      const name = Object.keys(invalid)[0]
      element.querySelector<HTMLElement>(`[name="${name}"], [data-field="${name}"] input:not([type=hidden])`)?.focus()
      return
    }
    await attempt.run(async () => {
      const secret = secretInput?.value ?? ''
      if (secretInput) secretInput.value = ''
      await change({ endpoint, name: values.name, base_url: values.base_url, trust, auth,
        concurrency_cap: Number(values.cap), queue_ms: Number(values.queue), transport_ms: Number(values.transport),
        retries: Number(values.retries), rate_per_minute: values.rate ? Number(values.rate) : null,
        pool_id: chosenPool?.id ?? '', credential_action: credential, secret,
        operations: adapters.filter((item) => routes.includes(reference(item))).map(({ adapter, version, path }) => ({ adapter, version, path })) })
      if (alive.current) finish.current()
    }, (error) => {
      if (!alive.current) return
      if (error.kind === 'freshness') setForcedPassword(true)
      else if (error.kind === 'endpoint-credential-conflict') setErrors({ credential: 'endpointCredentialConflict' })
      else if (error.kind === 'endpoint-pool-unavailable') setErrors({ pool: 'endpointPoolUnavailable' })
      else if (error.kind === 'endpoint-custody-unavailable') attempt.setFailure({ key: 'endpointCustodyUnavailable' })
      else if (error.kind === 'invalid') attempt.setFailure({ key: 'endpointInvalidConfiguration' })
      else setTerminal(error.kind === 'endpoint-changed' ? 'endpointChanged' : error.kind === 'missing' ? 'endpointMissing'
        : error.kind === 'denied' || error.kind === 'unauthenticated' ? 'endpointDenied' : 'poolUnconfirmed')
    })
  }
  const locked = attempt.busy || decided || !!terminal
  function field(key: keyof typeof values, label: Message, description?: Message, numeric = false) {
    return <TextInput name={key} label={t(label)} description={description && t(description)} value={values[key]}
      required={key !== 'rate'} data-autofocus={key === 'name' || undefined} readOnly={locked} autoComplete="off"
      inputMode={numeric ? 'numeric' : key === 'base_url' ? 'url' : undefined} size={fieldSize} classNames={textClasses}
      error={errors[key] && t(errors[key])} onChange={(event) => { mark(key); setValues({ ...values, [key]: event.currentTarget.value }) }} />
  }
  const pools = [...(poolPage?.pools ?? [])]
  if (chosenPool && !pools.some((pool) => pool.id === chosenPool.id)) pools.unshift({ ...chosenPool, description: '', version: '', concurrency_cap: 0 })
  const choices = [{ value: 'no-pool', label: t('endpointNoPool') }, ...pools.map((pool) => ({ value: pool.id,
    label: `${pool.name} · ${pool.id.slice(0, 8)}${pool.enabled ? '' : ` · ${t('poolDisabled')}`}`,
    disabled: !pool.enabled && pool.id !== chosenPool?.id }))]
  const configured = endpoint?.credential_configured
  const currentCredential = endpoint?.auth === 'none' ? 'endpointKeyless' : configured ? 'endpointStored' : 'endpointMissingCredential'
  return <WorkbenchDialog opened title={t(endpoint ? 'editEndpoint' : 'createEndpoint')} onClose={cancel} busy={attempt.busy} returnFocus={false}>
    <form method="post" ref={form} className="endpoint-form" aria-busy={attempt.busy} onSubmit={(event) => { void submit(event) }} noValidate>
      <div className="pools-form endpoint-form-fields">
        {endpoint && <p className="pool-reference">{t('endpointId')}: <code>{endpoint.id}</code> · {t('endpointRevision')}: {endpoint.version}</p>}
        {field('name', 'endpointName')}
        {field('base_url', 'endpointBase', 'endpointBaseHelp')}
        <div className="endpoint-field-grid">
          <WorkbenchSelect inDialog name="trust" data-field="trust" label={t('endpointTrust')} description={t('endpointTrustHelp')} required disabled={locked} value={trust}
            error={errors.trust && t(errors.trust)} data={[{ value: 'local', label: t('endpointLocal') }, { value: 'external', label: t('endpointExternal') }]}
            onChange={(value) => { mark('trust'); if (value === 'local' || value === 'external') setTrust(value) }} />
          <WorkbenchSelect inDialog name="auth" data-field="auth" label={t('endpointAuth')} description={t('endpointAuthHelp')} required disabled={locked} value={auth}
            error={errors.auth && t(errors.auth)} data={authModes.map((mode) => ({ value: mode, label: t(authLabel[mode]) }))}
            onChange={(value) => {
              if (!authModes.some((mode) => mode === value)) return
              const mode = value as AuthMode
              mark('auth'); setAuth(mode)
              if (!endpoint) setCredential(mode === 'none' ? 'unchanged' : 'replace')
              else if (mode === 'none' && credential === 'replace') setCredential('unchanged')
              setRoutes((existing) => existing.filter((ref) => adapters.some((adapter) => reference(adapter) === ref && adapter.auth_modes.includes(mode))))
            }} />
        </div>
        <fieldset className="endpoint-fields" data-field="operations" aria-describedby="endpoint-operations-help">
          <legend className="field-label">{t('endpointOperations')}</legend>
          <p id="endpoint-operations-help" className="field-description">{t(auth ? 'endpointOperationsHelp' : 'endpointOperationsPickAuth')}</p>
          {auth && adapters.filter((adapter) => adapter.auth_modes.includes(auth)).map((item) => <Checkbox key={reference(item)} size="xs"
            label={<>{t(operationLabel[item.operation] ?? 'endpointOperations')} · <code>{item.path}</code></>}
            description={`${item.adapter} · v${item.version}`} disabled={locked} checked={routes.includes(reference(item))}
            onChange={(event) => {
              const checked = event.currentTarget.checked
              mark('operations')
              setRoutes((existing) => [...existing.filter((ref) => !adapters.some((adapter) => reference(adapter) === ref && adapter.operation === item.operation)),
                ...(checked ? [reference(item)] : [])])
            }} />)}
          {errors.operations && <p className="field-error" role="alert">{t(errors.operations)}</p>}
        </fieldset>
        {(endpoint || auth) && <fieldset className="endpoint-fields">
          <legend className="field-label">{t('endpointCredential')}</legend>
          {endpoint ? <p className="field-description">{t('endpointSavedCredential', { status: t(currentCredential) })}</p>
            : auth === 'none' && <p className="field-description">{t('endpointNoCredentialRequired')}</p>}
          {endpoint && <WorkbenchSelect inDialog data-field="credential" label={t('endpointCredentialAction')} disabled={locked || !auth} value={credential}
            error={errors.credential && t(errors.credential)} data={[{ value: 'unchanged', label: t('endpointUnchanged') },
              ...(auth !== 'none' ? [{ value: 'replace', label: t('endpointReplace') }] : []),
              ...(configured ? [{ value: 'remove', label: t('endpointRemove') }] : [])]}
            onChange={(value) => { if (value === 'unchanged' || value === 'replace' || value === 'remove') { mark('credential'); setCredential(value) } }} />}
          {credential === 'replace' && <PasswordInput name="credential-secret" label={t('endpointNewSecret')} description={t('endpointSecretHelp')}
            size={fieldSize} classNames={passwordClasses} required readOnly={locked} autoComplete="new-password" maxLength={1024}
            error={errors['credential-secret'] && t(errors['credential-secret'])} visibilityToggleFocusable
            visibilityToggleButtonProps={{ 'aria-label': t('endpointToggleSecret') }} />}
          {credential === 'remove' && <Callout kind="notice">{t('endpointRemoveHelp')}</Callout>}
        </fieldset>}
        <fieldset className="endpoint-fields">
          <legend className="field-label">{t('endpointLimits')}</legend>
          {field('cap', 'poolCap', 'endpointCapHelp', true)}
          <WorkbenchSelect inDialog label={t('endpointPool')} description={t('endpointPoolHelp')} error={errors.pool && t(errors.pool)}
            value={chosenPool?.id ?? 'no-pool'} data={choices} searchable disabled={locked}
            onChange={(value) => { mark('pool'); setChosenPool(pools.find((pool) => pool.id === value) ?? null) }} />
          {poolFailed && <Callout>{t('poolReadFailed')}</Callout>}
          {(!poolPage && !poolFailed) && <p className="field-description" role="status">{t('linksLoading')}</p>}
          {(poolHistory.length > 0 || poolPage?.next || poolFailed) && <div className="pools-controls">
            {poolFailed && <Button className="button secondary" disabled={locked} onClick={() => { setPoolFailed(false); setPoolRevision((v) => v + 1) }}>{t('refreshLinks')}</Button>}
            <Button className="button secondary" disabled={locked || !poolHistory.length} onClick={() => {
              setPoolPage(undefined); setPoolFailed(false); setPoolHistory((v) => v.slice(0, -1))
            }}>{t('endpointPreviousPools')}</Button>
            <Button className="button secondary" disabled={locked || !poolPage?.next} onClick={() => {
              if (poolPage?.next) { setPoolHistory([...poolHistory, poolPage.next]); setPoolPage(undefined) }
            }}>{t('endpointMorePools')}</Button>
          </div>}
          <div className="endpoint-field-grid">
            {field('queue', 'endpointQueue', 'endpointQueueHelp', true)}{field('transport', 'endpointTransport', 'endpointTransportHelp', true)}
            {field('rate', 'endpointRate', 'endpointRateHelp', true)}{field('retries', 'endpointRetries', 'endpointRetriesHelp', true)}
          </div>
        </fieldset>
        {needsPassword && !terminal && <PasswordInput name="password" label={t('currentPassword')} description={t('adminFreshPasswordHelp')}
          size={fieldSize} classNames={passwordClasses} required readOnly={locked} autoComplete="current-password"
          visibilityToggleFocusable visibilityToggleButtonProps={{ 'aria-label': t('toggleCurrentPassword') }} />}
      </div>
      {terminal && <Callout>{t(terminal)}</Callout>}
      {attempt.failure && <Callout>{t(attempt.failure.key, { seconds: attempt.failure.seconds })}</Callout>}
      {decided && <Callout kind="notice">{t(attempt.busy ? 'waitForSave' : 'endpointDiscard')}</Callout>}
      <div className="form-actions">
        <Button className="button secondary" type="button" disabled={attempt.busy} onClick={cancel}>
          {t(decided ? 'stay' : terminal ? 'closeRefreshPool' : 'cancel')}
        </Button>
        {decided ? <Button className="button secondary" type="button" disabled={attempt.busy} onClick={() => {
          if (blocked.state === 'blocked') blocked.proceed()
          close(!!terminal)
        }}>{t('discard')}</Button> : !terminal && <Button className="button primary" ref={button} type="submit"
          disabled={attempt.busy || attempt.backoff || !!endpoint && !dirty}>
          {t(attempt.busy ? 'adminSubmitting' : needsPassword ? 'confirmPasswordAction' : endpoint ? 'saveEndpoint' : 'createEndpoint')}
        </Button>}
      </div>
    </form>
  </WorkbenchDialog>
}
