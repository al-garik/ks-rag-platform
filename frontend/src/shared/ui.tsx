import { createContext, useContext, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { Button, MantineProvider, createTheme, defaultVariantColorsResolver } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { readPreference, savePreference } from './locale'
import { WorkbenchSelect } from './controls'

const theme = createTheme({
  focusRing: 'auto',
  variantColorResolver: (input) => {
    const colors = defaultVariantColorsResolver(input)
    return input.variant === 'filled' && input.color === input.theme.primaryColor ? {
      ...colors, background: 'var(--primary)', hover: 'var(--primary-hover)', color: 'var(--primary-text)', hoverColor: 'var(--primary-text)',
    } : colors
  },
  fontFamily: 'system-ui, -apple-system, "Segoe UI", sans-serif', defaultRadius: 4,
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
    <MantineProvider theme={theme} forceColorScheme={appearance} cssVariablesResolver={() => ({
      variables: { '--mantine-color-body': 'var(--surface)', '--mantine-color-text': 'var(--text)', '--mantine-primary-color-filled': 'var(--primary)',
        '--mantine-primary-color-filled-hover': 'var(--primary-hover)', '--mantine-primary-color-contrast': 'var(--primary-text)',
        '--mantine-primary-color-light-color': 'var(--action)', '--mantine-color-placeholder': 'var(--muted)', '--mantine-color-dimmed': 'var(--muted)',
        '--mantine-color-error': 'var(--error)', '--mantine-color-disabled': 'var(--hover)', '--mantine-color-disabled-color': 'var(--muted)' },
      light: {}, dark: {},
    })}>{children}</MantineProvider>
  </ThemePreference.Provider>
}

const iconPaths = {
  account: <><circle cx="12" cy="8" r="3"/><path d="M5 20v-1a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v1"/></>,
  star: <path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-2.9-5.6 2.9 1.1-6.2L3 9.6l6.2-.9L12 3Z"/>,
  book: <path d="M4 5h5a3 3 0 0 1 3 3 3 3 0 0 1 3-3h5v13h-5a3 3 0 0 0-3 3 3 3 0 0 0-3-3H4V5Zm8 3v13"/>,
  leaf: <path d="M5 19c-3-6 2-13 14-14 1 11-5 17-11 14m-3 2 9-10"/>,
  chevron: <path d="m7 10 5 5 5-5"/>,
  users: <><circle cx="9" cy="8" r="3"/><path d="M3 19v-1a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v1M16 5a3 3 0 0 1 0 6m2 3a4 4 0 0 1 3 4v1"/></>,
  server: <><rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><path d="M7 7.5h.01M7 16.5h.01M12 7.5h5m-5 9h5"/></>,
  team: <><rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2M3 12c5 3 13 3 18 0m-9 1v3"/></>,
  plus: <path d="M12 5v14M5 12h14"/>,
  chevronLeft: <path d="m15 6-6 6 6 6"/>,
  chevronRight: <path d="m9 6 6 6-6 6"/>,
  alert: <><circle cx="12" cy="12" r="9"/><path d="M12 7v5m0 4h.01"/></>,
  check: <><circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/></>,
  sidebar: <><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/></>,
  detail: <><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M15 4v16"/></>,
  maximize: <path d="M9 4H4v5m11-5h5v5M4 15v5h5m11-5v5h-5"/>,
  restore: <path d="M4 9h5V4m11 5h-5V4M4 15h5v5m11-5h-5v5"/>,
  layout: <><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18m-6 0v11"/></>,
  close: <path d="m6 6 12 12M18 6 6 18"/>,
  more: <path strokeWidth="3" d="M5 12h.01m7 0h.01m7 0h.01"/>,
  search: <><circle cx="10.5" cy="10.5" r="5.5"/><path d="m15 15 5 5"/></>,
  help: <><circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 0 1 6 0c0 2-3 2-3 4m0 3h.01"/></>,
  exit: <><path d="M11 5H5v14h6m3-11 4 4-4 4m4-4H9"/></>,
}
export type IconName = keyof typeof iconPaths
export function Icon({ name }: { name: IconName }) {
  return <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{iconPaths[name]}</svg>
}
export function Brand() {
  const { t } = useTranslation()
  return <span className="brand"><svg width="23" height="23" viewBox="0 0 32 32" aria-hidden="true">
    <rect x="1" y="1" width="30" height="30" rx="5" fill="var(--brand-fill)"/>
    <path d="M10 8v16m0-7L21 8m-8 7 9 9" stroke="#fff" strokeWidth="2.3" fill="none" strokeLinecap="square"/>
  </svg><span className="brand-label">{t('product')}</span></span>
}

export function LanguageSelect({ id, descriptionId }: { id: string; descriptionId?: string }) {
  const { t, i18n } = useTranslation()
  return <WorkbenchSelect className="language-select" id={id} aria-label={t('language')} aria-describedby={descriptionId} value={i18n.language}
    data={[{ value: 'en', label: 'English' }, { value: 'ru', label: 'Русский' }]}
    renderOption={({ option }) => <span lang={option.value}>{option.label}</span>}
    onChange={(selected) => {
      const value = selected === 'ru' ? 'ru' : 'en'
      savePreference('language', value)
      void i18n.changeLanguage(value)
    }} />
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

export function TaskHeading({ title, description }: { title: string; description?: string }) {
  return <header className="task-heading"><Heading focus>{title}</Heading>{description && <p>{description}</p>}</header>
}

export function EntryFrame({ children }: { children: ReactNode }) {
  const { t } = useTranslation()
  const main = useRef<HTMLElement>(null)
  return <div className="entry-frame">
    <a className="skip-link" href="#entry-task" onClick={(event) => {
      // A new fragment would invalidate the one-time proof captured for this route.
      event.preventDefault()
      main.current?.focus()
    }}>{t('skip')}</a>
    <header className="topbar"><Brand /><LanguageSelect id="entry-language" /></header>
    <main ref={main} className="entry-main" id="entry-task" tabIndex={-1}><div className="entry-content">{children}</div></main>
    <footer className="entry-footer">{t('selfHosted')}</footer>
  </div>
}

export function NavButton({ to, children }: { to: string; children: ReactNode }) {
  return <Button component={Link} to={to} className="button primary">{children}</Button>
}
