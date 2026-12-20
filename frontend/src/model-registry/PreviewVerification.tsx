import { useEffect, useRef, useState } from 'react'
import { Button } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { identity, IdentityError, type PreviewCheck } from '../identity/api'

export function PreviewVerification({ csrf, onDenied }: { csrf: string; onDenied: () => void }) {
  const { t } = useTranslation()
  const [steps, setSteps] = useState<PreviewCheck[]>()
  const [outcomes, setOutcomes] = useState<Record<string, 'passed' | 'blocked' | 'full' | 'failed' | 'unknown'>>()
  const [working, setWorking] = useState(false)
  const [failed, setFailed] = useState(false)
  const scope = useRef<AbortController | undefined>(undefined)
  const claim = useRef(false)
  const denied = (error: unknown) => error instanceof IdentityError && (error.kind === 'denied' || error.kind === 'unauthenticated')
  useEffect(() => {
    const controller = new AbortController()
    scope.current = controller
    void identity.previewVerificationPlan(csrf, controller.signal).then((value) => {
      if (!controller.signal.aborted) setSteps(value)
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return
      if (denied(error)) onDenied()
      else setFailed(true)
    })
    return () => { controller.abort(); claim.current = false }
  }, [csrf, onDenied])

  function label(step: PreviewCheck) {
    return t(step.probe === 'discover' ? 'verificationDiscover' : step.probe === 'tei-info' ? 'verificationTeiInspect'
      : step.probe === 'embedding-shape' ? 'verificationShapeInspect' : step.probe === 'vision' ? 'verificationVision'
      : step.probe === 'tool-call' ? 'verificationToolCall' : step.probe === 'tool-result' ? 'verificationToolResult'
      : step.selection.operation === 'rerank' ? 'verificationRerank' : step.selection.operation ? 'verificationCheckModel' : 'verificationConnection')
  }
  async function run() {
    const signal = scope.current?.signal
    if (!signal || signal.aborted || claim.current || !steps?.length) return
    claim.current = true
    setWorking(true)
    function report(id: string, result: 'passed' | 'blocked' | 'full' | 'failed' | 'unknown') {
      if (!signal?.aborted) setOutcomes((before) => ({ ...before, [id]: result }))
    }
    let inProgress: string | undefined
    try {
      const exact = (step: PreviewCheck) => JSON.stringify([step.id, step.selection, step.probe])
      const refreshed = await identity.previewVerificationPlan(csrf, signal)
      if (refreshed.length !== steps.length || refreshed.some((step, index) => exact(step) !== exact(steps[index]))) {
        setFailed(true)
        return
      }
      // Validate every exact scope and consumed receipt before the first send.
      // Each send below still independently rechecks Gateway authority and pin.
      for (const step of refreshed) {
        if (signal.aborted) return
        const view = await identity.verification(step.selection, csrf, signal)
        const probe = step.probe ?? (step.selection.binding_id ? 'basic' : 'model-list')
        const existing = view.results.find(({ id }) => id === step.id)
        if (existing || step.used) {
          if (!step.own || !existing || !existing.current || existing.probe !== probe || existing.state !== 'settled') {
            report(step.id, 'unknown'); return
          }
          if (existing.code !== 'verified') { report(step.id, existing.code === 'at-capacity' ? 'full' : 'failed'); return }
        } else {
          if (view.results[0] && view.results[0].state !== 'settled') { report(step.id, 'unknown'); return }
          const reason = step.probe === 'tei-info' ? view.tei_reason : step.probe === 'embedding-shape' ? view.shape_reason : view.reason
          if (reason) { report(step.id, 'blocked'); return }
        }
      }
      for (const step of refreshed) {
        if (signal.aborted) break
        const view = await identity.verification(step.selection, csrf, signal)
        const existing = view.results.find(({ id }) => id === step.id)
        const probe = step.probe ?? (step.selection.binding_id ? 'basic' : 'model-list')
        if (existing || step.used) {
          if (!existing || !existing.current || existing.probe !== probe || existing.state !== 'settled') { report(step.id, 'unknown'); break }
          if (existing.code === 'verified') { report(step.id, 'passed'); continue }
          report(step.id, existing.code === 'at-capacity' ? 'full' : 'failed'); break
        }
        if (view.results[0] && view.results[0].state !== 'settled') { report(step.id, 'unknown'); break }
        inProgress = step.id
        const prepared = await identity.verificationCommand('prepare', step.selection, step.id, csrf, signal, view.results[0]?.id, step.probe ?? undefined)
        if (prepared !== 'prepared' || signal.aborted) { report(step.id, 'blocked'); break }
        const driven = await identity.verificationCommand('test', step.selection, step.id, csrf, signal, undefined, step.probe ?? undefined)
        if (driven !== 'recorded' || signal.aborted) { report(step.id, 'unknown'); break }
        const receipt = (await identity.verification(step.selection, csrf, signal)).results.find(({ id }) => id === step.id)
        if (!receipt || !receipt.current || receipt.probe !== probe || receipt.state !== 'settled') { report(step.id, 'unknown'); break }
        if (receipt.code !== 'verified') { report(step.id, receipt.code === 'at-capacity' ? 'full' : 'failed'); inProgress = undefined; continue }
        report(step.id, 'passed')
        inProgress = undefined
      }
    } catch (error) {
      if (!signal.aborted) {
        if (denied(error)) onDenied()
        else if (inProgress) report(inProgress, 'unknown')
        else setFailed(true)
      }
    } finally { if (!signal.aborted) setWorking(false) }
  }

  return <section className="endpoint-model-work" aria-label={t('verificationPreviewPlan')}>
    <h3>{t('verificationPreviewPlan')}</h3>
    <p>{t('verificationPreviewPlanScope')}</p>
    {failed ? <p>{t('verificationReadFailed')}</p> : !steps ? <p>{t('linksLoading')}</p> : !steps.length ? <p>{t('verificationPreviewPlanEmpty')}</p> : <>
      <ul>{steps.map((step) => <li key={step.id}><bdi>{step.target}</bdi> · {label(step)}
        {outcomes?.[step.id] && <> · {t(outcomes[step.id] === 'passed' ? 'verificationPreviewPassed' : outcomes[step.id] === 'blocked' ? 'verificationIntentRefused' : outcomes[step.id] === 'full' ? 'verificationCapacity' : outcomes[step.id] === 'failed' ? 'verificationPreviewFailed' : 'verificationAckUnknown')}</>}
      </li>)}</ul>
      <Button className="button primary" disabled={working || claim.current || steps.every(({ used }) => used)} onClick={() => void run()}>{t('verificationRunPreviewPlan')}</Button>
      {working && <p role="status">{t('verificationCheckingSetup')}</p>}
    </>}
  </section>
}
