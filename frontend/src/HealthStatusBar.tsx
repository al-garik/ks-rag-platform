import { useLocale, type Locale } from './locale'
import { HEALTH_DETAIL_ID, healthSummary, useHealth } from './health'

const labels: Record<Locale, { details: string }> = {
  ru: { details: 'Открыть сведения о проверке' },
  en: { details: 'Open check details' },
}

export function HealthStatusBar() {
  const { health } = useHealth()
  const { locale } = useLocale()

  const focusDetails = () => {
    const panel = document.getElementById(HEALTH_DETAIL_ID)
    if (!panel) return
    panel.focus({ preventScroll: true })
    panel.scrollIntoView({ block: 'nearest' })
  }

  return (
    <button
      type="button"
      className="statusbar-health"
      onClick={focusDetails}
      title={labels[locale].details}
      data-health={health.kind}
      aria-label={`${healthSummary(health, locale)}: ${labels[locale].details}`}
      aria-controls={HEALTH_DETAIL_ID}
    >
      <span className={`health-dot health-dot-${health.kind}`} aria-hidden="true" />
      <span
        className="statusbar-health-text"
        role="status"
        aria-live="polite"
        aria-atomic="true"
        aria-busy={health.kind === 'loading'}
      >
        {healthSummary(health, locale)}
      </span>
    </button>
  )
}
