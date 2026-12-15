import { useLayoutEffect, useState } from 'react'

export type PanelPreference = { width: number; open: boolean }
export type PanelBounds = { min: number; max: number; initial: number }
type LegacyPreference = { key: string; field: string }

function readPreference(key: string, bounds: PanelBounds, legacy?: LegacyPreference): PanelPreference {
  const defaults = { width: bounds.initial, open: true }
  try {
    const stored = localStorage.getItem(key)
    const migrate = stored === null && legacy
    const value = JSON.parse(stored ?? (migrate ? localStorage.getItem(migrate.key) : null) ?? 'null')
    if (value?.version !== 1) return defaults
    const width: unknown = migrate ? value[migrate.field] : value.width
    const open: unknown = migrate ? value[`${migrate.field}Open`] : value.open
    return {
      width: typeof width === 'number' && Number.isFinite(width) ? Math.min(bounds.max, Math.max(bounds.min, Math.round(width))) : bounds.initial,
      open: typeof open === 'boolean' ? open : true,
    }
  } catch { return defaults }
}

// Persist an allowlist of primitive fields, never a library layout tree or task payload.
export function usePanelPreference(key: string, bounds: PanelBounds, legacy?: LegacyPreference) {
  const [preference, setPreference] = useState(() => readPreference(key, bounds, legacy))
  useLayoutEffect(() => {
    try { localStorage.setItem(key, JSON.stringify({ version: 1, width: preference.width, open: preference.open })) } catch { /* optional browser preference */ }
  }, [key, preference])
  return {
    ...preference,
    setOpen(open: boolean) { setPreference((value) => value.open === open ? value : { ...value, open }) },
    setWidth(width: number) {
      if (!Number.isFinite(width)) return
      const next = Math.min(bounds.max, Math.max(bounds.min, Math.round(width)))
      setPreference((value) => value.width === next ? value : { ...value, width: next })
    },
    reset() { setPreference({ width: bounds.initial, open: true }) },
  }
}
