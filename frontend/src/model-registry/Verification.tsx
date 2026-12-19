import { useEffect, useMemo, useRef, useState } from 'react'
import { Button } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { identity, IdentityError, newOperationId, type VerificationResult, type VerificationSelection, type VerificationStatus } from '../identity/api'
import { useFeedback } from '../shared/overlays'

const preflight = new Map([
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
  ['provider-filtered', 'verificationFiltered'], ['no-chat-answer', 'verificationNoChatAnswer'], ['cancelled-before-send', 'verificationCancelled'],
  ...preflight,
])

export function Verification({ selection, active, csrf, onDenied }: {
  selection: VerificationSelection; active: boolean; csrf: string; onDenied: () => void
}) {
  const { t, i18n } = useTranslation()
  const toast = useFeedback()
  // The target key includes every saved revision and is not stored in preferences.
  const encoded = JSON.stringify(selection)
  const target: VerificationSelection = useMemo(() => JSON.parse(encoded), [encoded])
  const [status, setStatus] = useState<VerificationStatus>()
  const [unavailable, setUnavailable] = useState(false)
  const [checking, setChecking] = useState(false)
  const [notice, setNotice] = useState<'verificationAckUnknown' | 'verificationNoSend' | 'verificationIntentRefused'>()
  const [sending, setSending] = useState(false)
  const intent = useRef<{ id: string; phase: 'prepare' | 'test'; unknown?: boolean; observed?: boolean }>(undefined)
  const read = useRef<() => void>(() => {})
  const scope = useRef<AbortController | undefined>(undefined)
  const latest = status?.results[0]
  const tracking = sending || latest?.state === 'pending' || latest?.state === 'prepared'
  const trackingRef = useRef(tracking)
  trackingRef.current = tracking
  const binding = target.binding_id !== undefined
  const verifiedLabel: 'verificationChatConfirmed' | 'verificationConnectionConfirmed' = binding ? 'verificationChatConfirmed' : 'verificationConnectionConfirmed'
  const callbacks = useRef({ onDenied, toast, verifiedLabel })
  callbacks.current = { onDenied, toast, verifiedLabel }

  function denied(error: unknown) {
    return error instanceof IdentityError && (error.kind === 'denied' || error.kind === 'unauthenticated')
  }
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
              callbacks.current.toast(callbacks.current.verifiedLabel)
            }
            reading.observed = true
            setNotice(undefined)
          } else if (reading.unknown && reading.phase === 'prepare') {
            // A prepared command cannot send by itself. A new explicit action
            // still compares against the latest ledger head at preparation.
            setNotice('verificationNoSend')
            intent.current = undefined
          }
        }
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
      controller.abort(); window.clearInterval(timer); setSending(false)
      if (intent.current && !intent.current.observed) {
        intent.current.unknown = true
        setNotice(intent.current.phase === 'prepare' ? 'verificationNoSend' : 'verificationAckUnknown')
      }
    }
  }, [active, csrf, target])

  async function send() {
    const controller = scope.current
    if (!active || !controller || controller.signal.aborted || !status || status.reason || sending || tracking ||
        latest?.state === 'unresolved' || (intent.current && !intent.current.observed)) return
    const action = { id: newOperationId(), phase: 'prepare' as 'prepare' | 'test', unknown: false, observed: false }
    intent.current = action
    setNotice(undefined)
    setSending(true)
    try {
      const prepared = await identity.verificationCommand('prepare', target, action.id, csrf, controller.signal, latest?.id)
      if (controller.signal.aborted) return
      if (prepared !== 'prepared') {
        intent.current = undefined
        if (prepared !== 'replay') setNotice('verificationIntentRefused')
        return
      }
      action.phase = 'test'
      const receipt = await identity.verificationCommand('test', target, action.id, csrf, controller.signal)
      if (!controller.signal.aborted && receipt !== 'recorded' && receipt !== 'replay') {
        intent.current = undefined
        setNotice('verificationIntentRefused')
      }
    } catch (error) {
      if (controller.signal.aborted) return
      if (denied(error)) {
        setStatus(undefined); intent.current = undefined; callbacks.current.onDenied()
        return
      }
      if (!action.observed) {
        action.unknown = true
        setNotice(action.phase === 'prepare' ? 'verificationNoSend' : 'verificationAckUnknown')
      }
    } finally {
      if (!controller.signal.aborted) { setSending(false); read.current() }
    }
  }

  function outcome(result: VerificationResult, historical = false) {
    const code = result.code === 'verified' ? historical ? 'verificationHistoricalConfirmed' : verifiedLabel : result.code && outcomes.get(result.code)
    const label = result.state === 'pending' ? 'verificationPending'
      : result.state === 'prepared' ? 'verificationPrepared' : result.state === 'unresolved' ? 'verificationUncertain' : code || 'verificationFailed'
    return <><time dateTime={result.at}>{new Intl.DateTimeFormat(i18n.language, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(result.at))}</time>
      {' · '}{t(label)}{result.state === 'unresolved' && code ? ` ${t(code)}` : ''}</>
  }
  const current = status?.results.find((result) => result.current)
  const history = status?.results.filter((result) => result.id !== current?.id) ?? []
  const showLatest = latest && !latest.current && latest.state !== 'settled'
  return <section className="registry-verification" aria-label={t(binding ? 'verificationOperation' : 'verificationConnection')}>
    <p>{t(binding ? status?.reason === 'candidate-already-enabled' ? 'verificationAlreadyEnabled' : 'verificationCandidate' : !status || current || status.results.length ? 'verificationSaved' : 'endpointNotTested')}</p>
    <p role="status">{unavailable ? t('verificationReadFailed') : !status ? t('linksLoading') : latest?.state === 'unresolved'
      ? t('verificationBlockedByAttempt') : tracking ? t('verificationAwaiting') : status.reason
      ? t(preflight.get(status.reason) ?? 'verificationBlocked') : t('verificationEligible')}</p>
    {status?.retries_ignored && <p>{t('verificationRetries')}</p>}
    <div className="registry-verification-actions">
      <Button className="button primary" onClick={() => void send()} disabled={!active || !status || !!status.reason || checking || tracking || notice === 'verificationAckUnknown' || latest?.state === 'unresolved'}>
        {t(binding ? 'verificationOperation' : 'verificationConnection')}
      </Button>
      <Button className="button secondary" onClick={() => {
        // Read only. An unknown acknowledgement is never a reason to resend.
        read.current()
      }} disabled={!active || checking}>{t('verificationCheck')}</Button>
    </div>
    <div aria-live="polite">
      {notice && <p>{t(notice)}</p>}
      {current && <p>{outcome(current)}</p>}
      {binding && current?.code === 'verified' && <p>{t('verificationOptionalUntested')}</p>}
      {showLatest && <p>{t('verificationEarlier')}: {outcome(latest)}</p>}
    </div>
    {history.length > 0 && <details className="registry-technical"><summary>{t('verificationHistory')}</summary>
      <ul>{history.map((result) => <li key={result.id}>{outcome(result, true)}{' · '}{t(result.revisions.binding ? 'verificationBindingRevisions' : 'verificationEndpointRevision', result.revisions)}</li>)}</ul>
    </details>}
  </section>
}
