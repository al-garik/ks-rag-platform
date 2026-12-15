import { createContext, useContext, useEffect, useRef, useState, type CSSProperties, type KeyboardEvent } from 'react'
import { useMediaQuery, useViewportSize } from '@mantine/hooks'
import { useTranslation } from 'react-i18next'
import type { Message } from '../shared/locale'

const layoutKey = 'ks-workbench:layout'
const limits = { explorer: { min: 160, max: 400, initial: 200 }, detail: { min: 280, max: 600, initial: 360 } }
type Region = keyof typeof limits
const defaults = { version: 1, explorer: 200, explorerOpen: true, detail: 360, detailOpen: true } as const
const clamp = (width: number, min: number, max: number) => Math.min(max, Math.max(min, width))

function loadGeometry() {
  try {
    const value = JSON.parse(localStorage.getItem(layoutKey) ?? 'null')
    if (value?.version !== defaults.version) return { ...defaults }
    const size = (region: Region) => typeof value[region] === 'number' && Number.isFinite(value[region])
      ? clamp(Math.round(value[region]), limits[region].min, limits[region].max) : limits[region].initial
    return { version: defaults.version, explorer: size('explorer'), detail: size('detail'),
      explorerOpen: typeof value.explorerOpen === 'boolean' ? value.explorerOpen : defaults.explorerOpen,
      detailOpen: typeof value.detailOpen === 'boolean' ? value.detailOpen : defaults.detailOpen }
  } catch { return { ...defaults } }
}

export function useRegionLayout(hasDetail: boolean) {
  const [geometry, setGeometry] = useState(loadGeometry)
  const [focused, setFocused] = useState(false)
  const [navigationOverlay, setNavigationOverlay] = useState(false)
  const [narrowBack, setNarrowBack] = useState(false)
  const narrow = useMediaQuery('(max-width: 899px)', false, { getInitialValueInEffect: false })
  const viewport = useViewportSize()
  const width = viewport.width || window.innerWidth
  const explorerOpen = !focused && (narrow ? navigationOverlay : geometry.explorerOpen)
  const detailOpen = hasDetail && !focused && geometry.detailOpen && !(narrow && narrowBack)
  // Keep the table usable without overwriting preferred sizes when space is constrained.
  const explorerMax = Math.max(limits.explorer.min, Math.min(limits.explorer.max, width - 46 - 300 - (detailOpen ? limits.detail.min : 0)))
  const explorerWidth = clamp(geometry.explorer, limits.explorer.min, explorerMax)
  const detailMax = Math.max(limits.detail.min, Math.min(limits.detail.max, width - 46 - 300 - (explorerOpen ? explorerWidth : 0)))
  const detailWidth = clamp(geometry.detail, limits.detail.min, detailMax)
  useEffect(() => {
    try { localStorage.setItem(layoutKey, JSON.stringify(geometry)) } catch { /* usable without storage */ }
  }, [geometry])
  useEffect(() => { if (!narrow) { setNavigationOverlay(false); setNarrowBack(false) } }, [narrow])
  return {
    narrow, focused, explorerOpen, detailOpen, explorerWidth, detailWidth, explorerMax, detailMax,
    toggleFocus() { setFocused((value) => !value) },
    toggleExplorer() {
      if (focused) setFocused(false)
      if (narrow) setNavigationOverlay(!explorerOpen)
      else setGeometry((value) => ({ ...value, explorerOpen: !explorerOpen }))
    },
    closeNavigationOverlay() { setNavigationOverlay(false) },
    backToList() { setNarrowBack(true) },
    setDetail(open: boolean) {
      setNarrowBack(false)
      setGeometry((value) => value.detailOpen === open ? value : { ...value, detailOpen: open })
      if (open) setFocused(false)
    },
    resize(region: Region, next: number) {
      const max = region === 'explorer' ? explorerMax : detailMax
      setGeometry((value) => ({ ...value, [region]: clamp(Math.round(next), limits[region].min, max) }))
    },
    reset() { setFocused(false); setNavigationOverlay(false); setNarrowBack(false); setGeometry({ ...defaults }) },
  }
}

export const RegionLayout = createContext<ReturnType<typeof useRegionLayout> | null>(null)
export function useWorkbenchLayout() {
  const layout = useContext(RegionLayout)
  if (!layout) throw new Error('Workbench layout missing')
  return layout
}

export function ResizeHandle({ region, controls, label }: { region: Region; controls: string; label: Message }) {
  const { t } = useTranslation()
  const layout = useWorkbenchLayout()
  const width = region === 'explorer' ? layout.explorerWidth : layout.detailWidth
  const max = region === 'explorer' ? layout.explorerMax : layout.detailMax
  const direction = region === 'explorer' ? 1 : -1
  const drag = useRef<{ pointer: number; x: number; width: number } | null>(null)
  const [dragging, setDragging] = useState(false)
  function keyboard(event: KeyboardEvent) {
    const next = event.key === 'Home' ? limits[region].min : event.key === 'End' ? max
      : event.key === 'Enter' ? limits[region].initial
      : event.key === 'ArrowLeft' ? width - direction * 16 : event.key === 'ArrowRight' ? width + direction * 16 : undefined
    if (next === undefined) return
    event.preventDefault()
    layout.resize(region, next)
  }
  return <div role="separator" aria-label={t(label)} aria-description={t('resizeHelp')} aria-controls={controls} aria-orientation="vertical"
    aria-valuemin={limits[region].min} aria-valuemax={max} aria-valuenow={width} tabIndex={0} className="resize-handle"
    data-side={region === 'explorer' ? 'end' : 'start'} data-dragging={dragging || undefined} onKeyDown={keyboard}
    onPointerDown={(event) => {
      if (!event.isPrimary || event.button !== 0) return
      event.currentTarget.focus({ preventScroll: true })
      event.currentTarget.setPointerCapture(event.pointerId)
      drag.current = { pointer: event.pointerId, x: event.clientX, width }
      setDragging(true)
    }} onPointerMove={(event) => {
      const start = drag.current
      if (start?.pointer === event.pointerId) layout.resize(region, start.width + direction * (event.clientX - start.x))
    }} onLostPointerCapture={() => { drag.current = null; setDragging(false) }}
    onDoubleClick={() => layout.resize(region, limits[region].initial)} />
}

export const regionSize = (width: number): CSSProperties => ({ '--region-width': `${width}px` } as CSSProperties)
