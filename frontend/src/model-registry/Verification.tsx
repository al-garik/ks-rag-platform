import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { Button, PasswordInput } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { identity, IdentityError, newOperationId, type VerificationResult, type VerificationProbe, type VerificationSelection, type VerificationStatus, type TeiInspection } from '../identity/api'
import { useFeedback, WorkbenchDialog } from '../shared/overlays'
import { useSecretForm } from '../identity/AccountEntry'
import { useAttempt } from '../identity/Entry'
import { fieldSize, passwordClasses, WorkbenchSelect } from '../shared/controls'
import { Callout } from '../shared/ui'
import { operationLabels } from './ModelSettings'
import type { Message } from '../shared/locale'

const preflight = new Map([
  ['tei-prefix-unsupported', 'verificationTeiPrefix'], ['embedding-version-unknown', 'modelEmbeddingVersionUnknown'],
  ['invalid-saved-settings', 'bindingEmbeddingPending'],
  ['local-recovery-unavailable', 'verificationRecoveryUnavailable'],
  ['egress_denied', 'verificationApproval'], ['credential-unavailable', 'verificationCredential'],
  ['rate-policy-unsupported', 'verificationRatePolicy'], ['adapter-endpoint-incompatible', 'verificationUnsupported'],
  ['binding-changed', 'verificationStale'], ['candidate-already-enabled', 'verificationAlreadyEnabled'],
  ['forwarding-policy-incompatible', 'verificationForwarding'], ['capacity-unavailable', 'verificationCapacityDisabled'],
  ['endpoint-quarantined', 'verificationQuarantined'], ['endpoint-trust-revoked', 'verificationTrustRevoked'],
  ['binding-hard-blocked', 'verificationHardBlocked'], ['capacity-review-required', 'bindingCapacityReview'], ['applicable-pool-unavailable', 'verificationPoolUnavailable'],
])

const outcomes = new Map([
  ['at-capacity', 'verificationCapacity'], ['queue-expired', 'verificationExpired'],
  ['provider_auth', 'verificationProviderAuth'], ['provider_rate_limited', 'verificationProviderRate'],
  ['provider_http_status', 'verificationProviderStatus'], ['invalid_request', 'verificationInvalidRequest'], ['provider_protocol', 'verificationProtocol'], ['timeout', 'verificationTimeout'],
  ['egress_tls', 'verificationTLS'], ['transport', 'verificationTransport'], ['response_limit', 'verificationResponseLimit'],
  ['operator-reset', 'verificationRecovered'], ['confirmed-termination', 'verificationRecovered'],
  ['tei-id-unusable', 'verificationTeiIdUnusable'], ['chat-output-limit', 'verificationChatBudget'], ['vision-not-confirmed', 'verificationVisionNotConfirmed'],
  ['tool-call-not-confirmed', 'verificationToolCallNotConfirmed'], ['tool-result-not-confirmed', 'verificationToolResultNotConfirmed'],
  ['provider-filtered', 'verificationFiltered'], ['no-chat-answer', 'verificationNoChatAnswer'], ['cancelled-before-send', 'verificationCancelled'],
  ...preflight,
])

const featureLabels = {
  vision: { action: 'verificationVision', confirmed: 'verificationVisionConfirmed' },
  'tool-call': { action: 'verificationToolCall', confirmed: 'verificationToolCallConfirmed' },
  'tool-result': { action: 'verificationToolResult', confirmed: 'verificationToolResultConfirmed' },
} as const
const noFeatures: readonly (keyof typeof featureLabels)[] = []
function isFeature(probe: VerificationResult['probe']): probe is keyof typeof featureLabels { return probe in featureLabels }


export function Verification({ selection, active, loading, csrf, onDenied, fresh, reauthenticate, targetName, onAddDiscovered, onUseInspection, onUseDimension, preferNative = false, preferBinding = false, guided = false, features = noFeatures }: {
  selection: VerificationSelection; active: boolean; loading: boolean; csrf: string; onDenied: () => void; targetName: string; fresh: boolean; reauthenticate: (password: string) => Promise<void>; onAddDiscovered?: (id: string, trigger: HTMLElement) => void; features?: readonly (keyof typeof featureLabels)[]; onUseInspection?: (info: TeiInspection, trigger: HTMLElement) => void; onUseDimension?: (dimension: number, trigger: HTMLElement) => void; guided?: boolean; preferNative?: boolean; preferBinding?: boolean
}) {
  const { t, i18n } = useTranslation()
  const toast = useFeedback()
  // The target key includes every saved revision and is not stored in preferences.
  const encoded = JSON.stringify(selection)
  const target: VerificationSelection = useMemo(() => JSON.parse(encoded), [encoded])
  const [status, setStatus] = useState<VerificationStatus>()
  const [unavailable, setUnavailable] = useState(false)
  const [checking, setChecking] = useState(false)
  const [notice, setNotice] = useState<'verificationAckUnknown' | 'verificationNoSend' | 'verificationIntentRefused' | 'verificationEnableUnknown'>()
  const [sending, setSending] = useState(false)
  const [checkingSequence, setCheckingSequence] = useState(false)
  const commandActive = useRef(false)
  const [recoveryTarget, setRecoveryTarget] = useState<string>()
  const [recoveryNotice, setRecoveryNotice] = useState<'verificationReconcileUnknown'>()
  const intent = useRef<{ id: string; phase: 'prepare' | 'test'; unknown?: boolean; observed?: boolean }>(undefined)
  const read = useRef<() => void>(() => {})
  const scope = useRef<AbortController | undefined>(undefined)
  const latest = status?.results[0]
  const tracking = sending || latest?.state === 'pending' || latest?.state === 'prepared'
  const trackingRef = useRef(tracking)
  trackingRef.current = tracking
  const binding = target.binding_id !== undefined
  const embedding = target.operation === 'dense_embedding' || target.operation === 'learned_sparse_embedding'
  const actionLabel: Message = !binding ? 'verificationConnection' : target.operation === 'chat' ? 'verificationOperation'
    : target.operation === 'rerank' ? 'verificationRerank' : 'verificationEmbedding'
  const verifiedLabel: Message = !binding ? 'verificationConnectionConfirmed' : target.operation === 'chat' ? 'verificationChatConfirmed'
    : target.operation === 'rerank' ? 'verificationRerankConfirmed' : 'verificationEmbeddingConfirmed'
  const callbacks = useRef({ onDenied, toast, verifiedLabel })
  callbacks.current = { onDenied, toast, verifiedLabel }

  function denied(error: unknown) {
    return error instanceof IdentityError && (error.kind === 'denied' || error.kind === 'unauthenticated')
  }
  useEffect(() => { if (!active) setRecoveryTarget(undefined) }, [active])
  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    scope.current = controller
    let inFlight = false
    let again = false
    const load = () => {
      if (controller.signal.aborted) return
      if (inFlight) { again = true; return }
      const reading = intent.current
      inFlight = true
      setChecking(true)
      void identity.verification(target, csrf, controller.signal).then((value) => {
        if (controller.signal.aborted) return
        const original = value.results.find(({ id }) => id === reading?.id)
        if (reading && intent.current === reading) {
          if (original && original.state !== 'pending' && original.state !== 'prepared') {
            if (!reading.observed && original.current && original.code === 'verified') {
              callbacks.current.toast(original.probe === 'embedding-shape' ? 'verificationShapeConfirmed' : original.probe === 'tei-info' ? 'verificationTeiConfirmed' : original.probe === 'discover' ? 'verificationDiscoveryConfirmed' : isFeature(original.probe) ? featureLabels[original.probe].confirmed : callbacks.current.verifiedLabel)
            }
            if (!reading.observed) setNotice(undefined)
            reading.observed = true
          } else if (reading.unknown && reading.phase === 'prepare') {
            // A prepared command cannot send by itself. A new explicit action
            // still compares against the latest ledger head at preparation.
            setNotice('verificationNoSend')
            intent.current = undefined
          }
        }
        if (value.reason === 'candidate-already-enabled') setNotice((current) => current === 'verificationEnableUnknown' ? undefined : current)
        setStatus(value)
        setUnavailable(false)
      }).catch((error: unknown) => {
        if (controller.signal.aborted) return
        setStatus(undefined)
        setUnavailable(true)
        if (denied(error)) { intent.current = undefined; callbacks.current.onDenied() }
      }).finally(() => {
        inFlight = false
        if (!controller.signal.aborted) {
          if (again) { again = false; load() }
          else setChecking(false)
        }
      })
    }
    read.current = load
    load()
    const timer = window.setInterval(() => { if (trackingRef.current) load() }, 1000)
    return () => {
      controller.abort(); window.clearInterval(timer); setSending(false); setCheckingSequence(false); commandActive.current = false
      if (intent.current && !intent.current.observed) {
        intent.current.unknown = true
        setNotice(intent.current.phase === 'prepare' ? 'verificationNoSend' : 'verificationAckUnknown')
      }
    }
  }, [active, csrf, target])

  async function send(probe?: VerificationProbe, sequence?: readonly (VerificationProbe | undefined)[]) {
    const controller = scope.current
    if (!active || loading || !controller || controller.signal.aborted || !status || commandActive.current || tracking ||
        latest?.state === 'unresolved' || (intent.current && !intent.current.observed)) return
    let evidence = status
    const steps = sequence ?? [probe]
    commandActive.current = true
    setCheckingSequence(!!sequence)
    setNotice(undefined)
    setSending(true)
    try {
      for (const step of steps) {
        if (controller.signal.aborted) break
        const last = evidence.results[0]
        if (last && last.state !== 'settled') break
        if (step === 'tei-info' ? evidence.tei_reason : step === 'embedding-shape' ? evidence.shape_reason : evidence.reason) break
        const receiptProbe = step ?? (binding ? 'basic' : 'model-list')
        const prior = evidence.results.find((result) => result.current && result.probe === receiptProbe)
        // A guided retry resumes at the first unverified check. No accidental
        // repeats after reload or returning from a different panel.
        if (sequence && prior?.state === 'settled' && prior.code === 'verified') continue
        const action = { id: newOperationId(), phase: 'prepare' as 'prepare' | 'test', unknown: false, observed: false }
        intent.current = action
        const prepared = await identity.verificationCommand('prepare', target, action.id, csrf, controller.signal, last?.id, step)
        if (controller.signal.aborted) break
        if (prepared !== 'prepared') {
          intent.current = undefined
          if (prepared !== 'replay') setNotice('verificationIntentRefused')
          break
        }
        action.phase = 'test'
        const receipt = await identity.verificationCommand('test', target, action.id, csrf, controller.signal, undefined, step)
        if (controller.signal.aborted) break
        if (receipt !== 'recorded' && receipt !== 'replay') {
          intent.current = undefined
          setNotice('verificationIntentRefused')
          break
        }
        if (!sequence) break
        evidence = await identity.verification(target, csrf, controller.signal)
        if (controller.signal.aborted) break
        setStatus(evidence)
        const original = evidence.results.find((result) => result.id === action.id)
        if (!original || original.state !== 'settled') break
        action.observed = true
        // Keep independently verified evidence, but do not continue a batch
        // after any failed, refused or unknown response.
        if (original.code !== 'verified' || !original.current) break
      }
    } catch (error) {
      if (controller.signal.aborted) return
      if (denied(error)) {
        setStatus(undefined); intent.current = undefined; callbacks.current.onDenied()
        return
      }
      if (intent.current && !intent.current.observed) {
        intent.current.unknown = true
        setNotice(intent.current.phase === 'prepare' ? 'verificationNoSend' : 'verificationAckUnknown')
      }
    } finally {
      if (!controller.signal.aborted) { commandActive.current = false; setSending(false); setCheckingSequence(false); read.current() }
    }
  }

  async function enable() {
    const controller = scope.current
    if (!controller || controller.signal.aborted || commandActive.current || !status?.ready) return
    commandActive.current = true
    setSending(true)
    setNotice(undefined)
    try {
      const receipt = await identity.activateBinding(target, csrf, controller.signal)
      if (controller.signal.aborted) return
      if (receipt === 'recorded') toast('verificationEnabled')
      else if (receipt !== 'replay') setNotice('verificationIntentRefused')
    } catch (error) {
      if (controller.signal.aborted) return
      if (denied(error)) { setStatus(undefined); callbacks.current.onDenied() }
      else setNotice('verificationEnableUnknown')
    } finally {
      if (!controller.signal.aborted) { commandActive.current = false; setSending(false); read.current() }
    }
  }

  function probeLabel(probe: VerificationResult['probe']): Message {
    if (isFeature(probe)) return featureLabels[probe].action
    if (probe === 'discover') return 'verificationDiscover'
    if (probe === 'tei-info') return 'verificationTeiInspect'
    if (probe === 'embedding-shape') return 'verificationShapeInspect'
    if (probe === 'model-list') return 'verificationConnection'
    return 'verificationHistoricalOperation'
  }
  function outcome(result: VerificationResult, historical = false) {
    const code = result.code === 'verified' ? historical ? 'verificationHistoricalConfirmed' : result.probe === 'embedding-shape' ? 'verificationShapeConfirmed' : result.probe === 'tei-info' ? 'verificationTeiConfirmed' : result.probe === 'discover' ? 'verificationDiscoveryConfirmed' : isFeature(result.probe) ? featureLabels[result.probe].confirmed : verifiedLabel : result.code && outcomes.get(result.code)
    const label = result.state === 'pending' ? 'verificationPending'
      : result.state === 'prepared' ? 'verificationPrepared' : result.state === 'unresolved' ? 'verificationUncertain' : code || 'verificationFailed'
    return <><time dateTime={result.at}>{new Intl.DateTimeFormat(i18n.language, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(result.at))}</time>
      {' · '}{t(label)}{result.state === 'unresolved' && code ? ` ${t(code)}` : ''}</>
  }
  const current = status?.results.find((result) => result.current && (result.probe === 'basic' || result.probe === 'model-list'))
  const discovery = status?.results.find((result) => result.current && result.probe === 'discover')
  const inspection = status?.results.find((result) => result.current && result.probe === 'tei-info')
  const shape = status?.results.find((result) => result.current && result.probe === 'embedding-shape')
  const featureResults = features.map((probe) => ({ probe, result: status?.results.find((item) => item.current && item.probe === probe) }))
  const shown = new Set([current?.id, discovery?.id, inspection?.id, shape?.id, ...featureResults.map(({ result }) => result?.id)])
  const history = status?.results.filter((result) => !shown.has(result.id)) ?? []
  const showLatest = latest && !latest.current && latest.state !== 'settled'
  const busy = !active || loading || !status || checking || tracking || notice === 'verificationAckUnknown' || latest?.state === 'unresolved'
  const actionDisabled = busy || !!status?.reason
  const selectedControl: VerificationProbe = onUseInspection && (preferNative || status?.inspection) ? 'tei-info' : 'discover'
  const guidedSteps: (VerificationProbe | undefined)[] = !binding ? [selectedControl]
    : embedding && !!status?.reason ? ['embedding-shape'] : [undefined, ...features]
  const useSavedBinding = !binding && preferBinding && selectedControl !== 'tei-info'
  const guidedReason = !binding && selectedControl === 'tei-info' ? status?.tei_reason
    : guidedSteps[0] === 'embedding-shape' ? status?.shape_reason : status?.reason
  const operationOnlyHelp = !!status?.reason && (!guided || !!guidedReason)
  const additionalEvidence = binding && !status?.ready && current?.code === 'verified' && featureResults.every(({ result }) => result?.code === 'verified')
  const stateLabel = status?.reason === 'candidate-already-enabled' ? 'verificationEnabled'
    : status?.ready ? 'verificationReady' : 'verificationSetupSaved'
  return <section className="registry-verification" aria-label={t(actionLabel)}>
    <p>{t(guided ? stateLabel : binding ? status?.reason === 'candidate-already-enabled' ? 'verificationAlreadyEnabled' : target.operation === 'chat' ? 'verificationCandidate' : 'verificationOperationCandidate' : !status || current || status.results.length ? 'verificationSaved' : 'endpointNotTested')}</p>
    <p role="status">{unavailable ? t('verificationReadFailed') : !status ? t('linksLoading') : latest?.state === 'unresolved'
      ? t('verificationBlockedByAttempt') : checkingSequence ? t('verificationCheckingSetup') : tracking ? t('verificationAwaiting') : operationOnlyHelp
      ? t(preflight.get(guided ? guidedReason! : status.reason!) ?? 'verificationBlocked') : guided ? '' : t('verificationEligible')}</p>
    {guided && <div className="registry-verification-actions">
      {useSavedBinding && <p>{t('verificationCheckSavedOperation')}</p>}
      {!useSavedBinding && status?.reason !== 'candidate-already-enabled' && !status?.ready && !additionalEvidence && <Button className="button primary" disabled={busy || !!guidedReason}
        onClick={() => void send(undefined, guidedSteps)}>{t(binding ? 'verificationCheckModel' : 'verificationConnectAndCheck')}</Button>}
      {additionalEvidence && <p>{t('verificationActivationNeedsEvidence')}</p>}
      {status?.ready && <Button className="button primary" disabled={busy} onClick={() => void enable()}>{t('verificationEnable')}</Button>}
      {(notice === 'verificationAckUnknown' || notice === 'verificationEnableUnknown' || unavailable || latest?.state === 'unresolved') &&
        <Button className="button secondary" disabled={!active || loading || checking} onClick={() => read.current()}>{t('verificationCheck')}</Button>}
    </div>}
    {!guided && status?.ready && <Button className="button primary" disabled={busy} onClick={() => void enable()}>{t('verificationEnable')}</Button>}
    {guided ? <details className="registry-technical"><summary>{t('verificationAdvanced')}</summary>
      {status?.retries_ignored && <p>{t('verificationRetries')}</p>}
    <div className="registry-verification-actions">
      <Button className="button primary" onClick={() => void send()} disabled={actionDisabled}>
        {t(actionLabel)}
      </Button>
      {onAddDiscovered && <Button className="button secondary" onClick={() => void send('discover')} disabled={actionDisabled}>
        {t('verificationDiscover')}
      </Button>}
      {embedding && <Button className="button secondary" onClick={() => void send('embedding-shape')} disabled={busy || !!status?.shape_reason}>
        {t('verificationShapeInspect')}
      </Button>}
      {onUseInspection && <Button className="button secondary" onClick={() => void send('tei-info')} disabled={busy || !!status?.tei_reason}>
        {t('verificationTeiInspect')}
      </Button>}
      <Button className="button secondary" onClick={() => {
        // Read only. An unknown acknowledgement is never a reason to resend.
        read.current()
      }} disabled={!active || loading || checking}>{t('verificationCheck')}</Button>
    </div>
    </details> : <>
      {status?.retries_ignored && <p>{t('verificationRetries')}</p>}
    <div className="registry-verification-actions">
      <Button className="button primary" onClick={() => void send()} disabled={actionDisabled}>
        {t(actionLabel)}
      </Button>
      {onAddDiscovered && <Button className="button secondary" onClick={() => void send('discover')} disabled={actionDisabled}>
        {t('verificationDiscover')}
      </Button>}
      {embedding && <Button className="button secondary" onClick={() => void send('embedding-shape')} disabled={busy || !!status?.shape_reason}>
        {t('verificationShapeInspect')}
      </Button>}
      {onUseInspection && <Button className="button secondary" onClick={() => void send('tei-info')} disabled={busy || !!status?.tei_reason}>
        {t('verificationTeiInspect')}
      </Button>}
      <Button className="button secondary" onClick={() => {
        // Read only. An unknown acknowledgement is never a reason to resend.
        read.current()
      }} disabled={!active || loading || checking}>{t('verificationCheck')}</Button>
    </div>
    </>}
    {active && recoveryTarget && <RecoveryDialog targetName={targetName} fresh={fresh}
      refresh={() => { setRecoveryTarget(undefined); read.current() }} reauthenticate={reauthenticate} close={() => setRecoveryTarget(undefined)}
      reconcile={async () => {
        const controller = scope.current
        if (!controller || controller.signal.aborted) throw new IdentityError('unavailable')
        try {
          const receipt = await identity.verificationCommand('reconcile', target, recoveryTarget, csrf, controller.signal)
          if (controller.signal.aborted) return
          if (receipt === 'recorded') { setRecoveryTarget(undefined); callbacks.current.toast('verificationRecovered'); return }
          if (receipt === 'proof-unavailable' || receipt === 'conflict') return 'proof-unavailable'
          throw new IdentityError('unavailable')
        } catch (error) {
          if (controller.signal.aborted) return
          if (denied(error)) { setStatus(undefined); callbacks.current.onDenied(); return }
          if (error instanceof IdentityError && error.kind === 'freshness') throw error
          setRecoveryTarget(undefined); setRecoveryNotice('verificationReconcileUnknown')
        } finally { if (!controller.signal.aborted) read.current() }
      }} />}
    <div aria-live="polite">
      {recoveryNotice && latest?.state === 'unresolved' && <p>{t(recoveryNotice)}</p>}
      {notice && <p>{t(notice)}</p>}
      {current && <p>{outcome(current)}</p>}
      {discovery && <p>{outcome(discovery)}</p>}
      {inspection && <p>{outcome(inspection)}</p>}
      {shape && <p>{outcome(shape)}</p>}
      {embedding && status?.shape_reason && status.shape_reason !== status.reason && <p>{t(preflight.get(status.shape_reason) ?? 'verificationBlocked')}</p>}
      {onUseInspection && status?.tei_reason && status.tei_reason !== status.reason && <p>{t(preflight.get(status.tei_reason) ?? 'verificationBlocked')}</p>}
      {binding && target.operation === 'chat' && current?.code === 'verified' && !features.length && <p>{t('verificationOptionalUntested')}</p>}
      {showLatest && <p>{t('verificationEarlier')}: {outcome(latest)}</p>}
    </div>
    {features.length > 0 && <fieldset className="registry-feature-checks">
      <legend>{t('verificationDeclaredFeatures')}</legend>
      {featureResults.map(({ probe, result }) => <div key={probe}>
        {guided ? <strong>{t(featureLabels[probe].action)}</strong> : <Button className="button secondary" disabled={actionDisabled} onClick={() => void send(probe)}>{t(featureLabels[probe].action)}</Button>}
        <p aria-live="polite">{result ? outcome(result) : t('verificationFeatureUntested')}</p>
      </div>)}
    </fieldset>}
    {active && latest?.recovery && <Button className="button secondary" disabled={loading || checking || !!recoveryTarget}
      onClick={() => { setRecoveryNotice(undefined); setRecoveryTarget(latest.id) }}>{t('verificationReconcile')}</Button>}
    {onAddDiscovered && status?.catalog && <DiscoveredModels key={status.catalog.id} catalog={status.catalog}
      disabled={actionDisabled} onAdd={onAddDiscovered} />}
    {onUseInspection && status?.inspection && <InspectionResult info={status.inspection} disabled={busy || !!status.tei_reason} use={onUseInspection} />}
    {status?.shape && <div className="registry-discovered-models">
      {status.shape.dimension !== null ? <>
        <p>{t('verificationShapeDimension', { count: status.shape.dimension })}</p>
        {onUseDimension && <Button className="button secondary" disabled={busy || !!status.shape_reason}
          onClick={(event) => { if (status.shape?.dimension) onUseDimension(status.shape.dimension, event.currentTarget) }}>{t('verificationUseDimension')}</Button>}
      </> : <p>{t('verificationShapeSparse', { count: status.shape.sparse_entries })}</p>}
    </div>}
    {latest?.recovery && <details className="registry-technical"><summary>{t('verificationRecoveryReference')}</summary>
      <code>{latest.id}</code>
    </details>}
    {history.length > 0 && <details className="registry-technical"><summary>{t('verificationHistory')}</summary>
      <ul>{history.map((result) => <li key={result.id}>{t(probeLabel(result.probe))}{' · '}{outcome(result, true)}{' · '}{t(result.revisions.binding ? 'verificationBindingRevisions' : 'verificationEndpointRevision', result.revisions)}</li>)}</ul>
    </details>}
  </section>
}

function InspectionResult({ info, disabled, use }: { info: TeiInspection; disabled: boolean; use: (info: TeiInspection, trigger: HTMLElement) => void }) {
  const { t, i18n } = useTranslation()
  const number = new Intl.NumberFormat(i18n.language)
  return <div className="registry-discovered-models">
    <dl className="pool-settings">
      <div><dt>{t('modelExactId')}</dt><dd><bdi>{info.model_id}</bdi></dd></div>
      <div><dt>{t('verificationTeiRevision')}</dt><dd>{info.model_revision === null ? t('modelUnknownRevision') : <bdi>{info.model_revision}</bdi>}</dd></div>
      <div><dt>{t('bindingOperation')}</dt><dd>{info.operation === null ? t('verificationTeiOperationUnknown') : t(operationLabels[info.operation])}</dd></div>
      <div><dt>{t('verificationTeiInputLimit')}</dt><dd>{info.max_input_length === null ? t('endpointRateUnset') : number.format(info.max_input_length)}</dd></div>
    </dl>
    <p>{t(info.operation === 'learned_sparse_embedding' ? 'verificationTeiSparseUnresolved' : info.operation === 'dense_embedding' ? 'verificationTeiDenseUnresolved' : 'verificationTeiNotTested')}</p>
    <Button className="button secondary" disabled={disabled || info.operation === null} onClick={(event) => use(info, event.currentTarget)}>{t('verificationTeiUse')}</Button>
  </div>
}

function DiscoveredModels({ catalog, disabled, onAdd }: {
  catalog: NonNullable<VerificationStatus['catalog']>; disabled: boolean; onAdd: (id: string, trigger: HTMLElement) => void
}) {
  const { t } = useTranslation()
  const [selected, setSelected] = useState<string | null>(null)
  if (!catalog.ids.length) return <p>{t('verificationDiscoveryEmpty')}</p>
  return <div className="registry-discovered-models">
    <WorkbenchSelect searchable label={t('verificationDiscoveredModel')} description={t('verificationDiscoveryScope')}
      placeholder={t('verificationDiscoverySelect')} nothingFoundMessage={t('verificationDiscoveryNoMatch')}
      value={selected} onChange={setSelected} data={catalog.ids} disabled={disabled} />
    {catalog.truncated && <p>{t('verificationDiscoveryTruncated')}</p>}
    <Button className="button secondary" onClick={(event) => { if (selected && catalog.ids.includes(selected)) onAdd(selected, event.currentTarget) }}
      disabled={disabled || !selected}>{t('verificationAddSelected')}</Button>
  </div>
}

function RecoveryDialog({ fresh, targetName, reauthenticate, reconcile, close, refresh }: {
  targetName: string; fresh: boolean; reauthenticate: (password: string) => Promise<void>;
  reconcile: () => Promise<'proof-unavailable' | void>; close: () => void; refresh: () => void
}) {
  const { t } = useTranslation()
  const attempt = useAttempt()
  const form = useSecretForm()
  const [requirePassword, setRequirePassword] = useState(false)
  const verifyPassword = requirePassword || !fresh

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const input = event.currentTarget.elements.namedItem('password') as HTMLInputElement | null
    await attempt.run(async () => {
      if (verifyPassword && input) {
        const password = input.value
        input.value = ''
        await reauthenticate(password)
        setRequirePassword(false)
      } else if (!verifyPassword && await reconcile() === 'proof-unavailable') {
        attempt.setFailure({ key: 'verificationProofUnavailable' })
      }
    }, (error) => {
      if (error.kind === 'freshness') setRequirePassword(true)
      else attempt.setFailure({ key: error.kind === 'credentials' ? 'currentPasswordRejected' : 'requestUnavailable' })
    })
  }
  return <WorkbenchDialog busy={attempt.busy} opened onClose={close} title={t('verificationReconcile')}>
    <p className="command-target"><bdi>{targetName}</bdi></p>
    <p>{t('verificationReconcileHelp')}</p>
    <form method="post" ref={form} onSubmit={(event) => { void submit(event) }} className="command-form" aria-busy={attempt.busy}>
      {verifyPassword && <PasswordInput size={fieldSize} classNames={passwordClasses} name="password" label={t('currentPassword')}
        description={t('adminFreshPasswordHelp')} autoComplete="current-password" required readOnly={attempt.busy}
        visibilityToggleFocusable visibilityToggleButtonProps={{ 'aria-label': t('toggleCurrentPassword') }} />}
      {attempt.failure && <Callout>{t(attempt.failure.key, { seconds: attempt.failure.seconds })}</Callout>}
      <div className="form-actions">
        <Button className="button secondary" type="button" data-autofocus disabled={attempt.busy} onClick={close}>{t('cancel')}</Button>
        {attempt.failure?.key === 'verificationProofUnavailable' ?
          <Button className="button primary" type="button" onClick={refresh}>{t('verificationCheck')}</Button> :
          <Button className="button primary" type="submit" disabled={attempt.busy || attempt.backoff}>
            {t(verifyPassword ? 'confirmPasswordAction' : 'verificationReconcile')}
          </Button>}
      </div>
    </form>
  </WorkbenchDialog>
}
