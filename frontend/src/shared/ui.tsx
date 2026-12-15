import { createContext, useContext, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { Button, MantineProvider, createTheme } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { readPreference, savePreference } from './locale'

const theme = createTheme({
  fontFamily: 'system-ui, -apple-system, "Segoe UI", sans-serif', defaultRadius: 5,
  components: {
    Button: Button.extend({ defaultProps: { size: 'sm' } }),
  },
})

type Appearance = 'light' | 'dark'
const ThemePreference = createContext<{ appearance: Appearance; setAppearance: (value: Appearance) => void }>({
  appearance: 'light', setAppearance: () => undefined,
})
export const useAppearance = () => useContext(ThemePreference)

export function PreferencesProvider({ children }: { children: ReactNode }) {
  const { t, i18n } = useTranslation()
  const [appearance, update] = useState<Appearance>(() => {
    const saved = readPreference('appearance')
    return saved === 'dark' || saved === 'light' ? saved
      : matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  })
  useLayoutEffect(() => {
    document.documentElement.lang = i18n.language
    document.title = t('product')
  }, [i18n.language, t])
  return <ThemePreference.Provider value={{ appearance, setAppearance(value) { update(value); savePreference('appearance', value) } }}>
    <MantineProvider theme={theme} forceColorScheme={appearance}>{children}</MantineProvider>
  </ThemePreference.Provider>
}

const iconPaths = {
  account: <><circle cx="12" cy="8" r="3"/><path d="M5 20v-1a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v1"/></>,
  star: <path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-2.9-5.6 2.9 1.1-6.2L3 9.6l6.2-.9L12 3Z"/>,
  book: <path d="M4 5h5a3 3 0 0 1 3 3 3 3 0 0 1 3-3h5v13h-5a3 3 0 0 0-3 3 3 3 0 0 0-3-3H4V5Zm8 3v13"/>,
  leaf: <path d="M5 19c-3-6 2-13 14-14 1 11-5 17-11 14m-3 2 9-10"/>,
  chevron: <path d="m7 10 5 5 5-5"/>,
  users: <><circle cx="9" cy="8" r="3"/><path d="M3 19v-1a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v1M16 5a3 3 0 0 1 0 6m2 3a4 4 0 0 1 3 4v1"/></>,
  chevronLeft: <path d="m15 6-6 6 6 6"/>,
  chevronRight: <path d="m9 6 6 6-6 6"/>,
  alert: <><circle cx="12" cy="12" r="9"/><path d="M12 7v5m0 4h.01"/></>,
  check: <><circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/></>,
  exit: <><path d="M11 5H5v14h6m3-11 4 4-4 4m4-4H9"/></>,
}
export function Icon({ name }: { name: keyof typeof iconPaths }) {
  return <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{iconPaths[name]}</svg>
}
export function Brand() {
  const { t } = useTranslation()
  return <span className="brand"><svg width="23" height="23" viewBox="0 0 32 32" aria-hidden="true">
    <rect x="1" y="1" width="30" height="30" rx="5" fill="var(--brand-fill)"/>
    <path d="M10 8v16m0-7L21 8m-8 7 9 9" stroke="#fff" strokeWidth="2.3" fill="none" strokeLinecap="square"/>
  </svg>{t('product')}</span>
}

export function LanguageSelect({ id }: { id: string }) {
  const { t, i18n } = useTranslation()
  return <select className="select" id={id} aria-label={t('language')} value={i18n.language} onChange={(event) => {
    const value = event.currentTarget.value === 'ru' ? 'ru' : 'en'
    savePreference('language', value)
    void i18n.changeLanguage(value)
  }}>
    <option value="en" lang="en">English</option><option value="ru" lang="ru">Русский</option>
  </select>
}

export function Callout({ kind = 'error', children }: { kind?: 'error' | 'notice'; children: ReactNode }) {
  return <div className={`callout callout-${kind}`} role={kind === 'error' ? 'alert' : 'status'}>
    <Icon name={kind === 'error' ? 'alert' : 'check'} /><div>{children}</div>
  </div>
}

export function Heading({ children, focus = false }: { children: ReactNode; focus?: boolean }) {
  const element = useRef<HTMLHeadingElement>(null)
  useLayoutEffect(() => { if (focus) element.current?.focus({ preventScroll: true }) }, [focus])
  return <h1 ref={element} tabIndex={-1}>{children}</h1>
}

export function EntryFrame({ children }: { children: ReactNode }) {
  const { t } = useTranslation()
  return <div className="entry-frame">
    <header className="topbar"><Brand /><LanguageSelect id="entry-language" /></header>
    <main className="entry-main"><div className="entry-panel">{children}</div></main>
    <footer className="entry-footer">{t('selfHosted')}</footer>
  </div>
}

export function NavButton({ to, children }: { to: string; children: ReactNode }) {
  return <Button component={Link} to={to} className="button primary">{children}</Button>
}
