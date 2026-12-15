import { useEffect, useRef, type ReactNode } from 'react'
import { useElementSize } from '@mantine/hooks'
import { Group, Panel, Separator, type PanelImperativeHandle } from 'react-resizable-panels'
import { useTranslation } from 'react-i18next'
import type { Message } from '../shared/locale'
import type { PanelBounds } from './geometry'

// Product wrapper for a two-region horizontal split. Features needing other shapes
// can compose their own groups or use ordinary React; this does not model tasks.
export function OptionalSplit({ primary, secondary, side, id, label, mode, bounds, preferred, onResize, primaryMin, className }: {
  primary: ReactNode; secondary: ReactNode; side: 'start' | 'end'; id: string; label: Message
  mode: 'split' | 'primary' | 'secondary'; bounds: PanelBounds; preferred: number; onResize: (width: number) => void
  primaryMin: number; className?: string
}) {
  const { t } = useTranslation()
  const { ref, width } = useElementSize<HTMLDivElement>()
  const pane = useRef<PanelImperativeHandle>(null)
  const split = mode === 'split'
  const secondaryId = `${id}-secondary`
  // Keep the library constraints fixed while the containing (possibly nested) split resizes.
  const requested = Math.min(preferred, Math.max(bounds.min, width - primaryMin))
  useEffect(() => {
    if (!width || !pane.current) return
    const widthNow = pane.current.getSize().inPixels
    const target = mode === 'split' ? requested : mode === 'secondary' ? width : 0
    if (Math.abs(widthNow - target) >= 0.5) pane.current.resize(target)
  }, [requested, mode, width])
  const secondaryPane = <Panel key="secondary" id={secondaryId} panelRef={pane} className="split-content" style={{ overflow: 'visible' }}
    minSize={split ? bounds.min : mode === 'secondary' ? '100%' : 0} maxSize={split ? bounds.max : mode === 'secondary' ? '100%' : 0}
    defaultSize={mode === 'primary' ? 0 : mode === 'secondary' ? '100%' : bounds.initial} groupResizeBehavior="preserve-pixel-size">
    {secondary}
  </Panel>
  const primaryPane = <Panel key="primary" id={`${id}-primary`} minSize={split ? primaryMin : 0} className="split-content" style={{ overflow: 'visible' }}>{primary}</Panel>
  const separator = split && <Separator key="separator" aria-label={t(label)} aria-description={t('resizeHelp')} className="split-divider"
    onKeyDownCapture={(event) => {
      if (event.key !== 'Enter') return
      event.preventDefault()
      onResize(bounds.initial)
      pane.current?.resize(bounds.initial)
    }} />
  return <Group id={id} orientation="horizontal" elementRef={ref} className={`optional-split${className ? ` ${className}` : ''}`}
    disabled={!split} resizeTargetMinimumSize={{ fine: 9, coarse: 24 }}
    onLayoutChanged={(layout, meta) => {
      // Resize completion can run before React applies the new DOM width (keyboard/double-click).
      if (split && width && meta.isUserInteraction) onResize(layout[secondaryId] * width / 100)
    }}>
    {side === 'start' ? [secondaryPane, separator, primaryPane] : [primaryPane, separator, secondaryPane]}
  </Group>
}
