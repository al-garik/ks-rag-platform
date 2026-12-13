import type { ReactNode } from 'react'
import { SegmentedControl, useMantineColorScheme } from '@mantine/core'
import { useLocale } from './locale'

const labels = {
  ru: { language: 'Язык', appearance: 'Тема', light: 'Светлая', dark: 'Тёмная', skip: 'К основному содержимому', navigation: 'Навигация приложения', complementary: 'Дополнительная область', status: 'Состояние приложения' },
  en: { language: 'Language', appearance: 'Theme', light: 'Light', dark: 'Dark', skip: 'Skip to main content', navigation: 'Application navigation', complementary: 'Complementary region', status: 'Application status' },
}

type ApplicationShellProps = {
  children: ReactNode
  navigation?: ReactNode
  complementary?: ReactNode
  statusBar?: ReactNode
}

export function ApplicationShell({ children, navigation, complementary, statusBar }: ApplicationShellProps) {
  const { locale, setLocale } = useLocale()
  const { colorScheme, setColorScheme } = useMantineColorScheme()
  const text = labels[locale]
  const hasNavigation = navigation != null && typeof navigation !== 'boolean'
  const hasComplementary = complementary != null && typeof complementary !== 'boolean'
  const hasStatusBar = statusBar != null && typeof statusBar !== 'boolean'

  return (
    <div className="app-frame">
      <a className="skip-link" href="#main">{text.skip}</a>
      <header className="app-header">
        <div className="app-header-inner">
          <div className="app-brand" aria-label="Knowledge & Research Platform">
            <span className="brand-mark" aria-hidden="true">K</span>
            <span className="brand-name">Knowledge &amp; Research Platform</span>
          </div>
          <div className="app-preferences">
            <div className="preference">
              <span className="preference-label" id="preference-language">{text.language}</span>
              <SegmentedControl
                aria-labelledby="preference-language"
                size="sm"
                value={locale}
                onChange={(value) => setLocale(value as 'ru' | 'en')}
                data={[{ value: 'ru', label: 'RU' }, { value: 'en', label: 'EN' }]}
              />
            </div>
            <div className="preference">
              <span className="preference-label" id="preference-appearance">{text.appearance}</span>
              <SegmentedControl
                aria-labelledby="preference-appearance"
                size="sm"
                value={colorScheme === 'dark' ? 'dark' : 'light'}
                onChange={(value) => setColorScheme(value as 'light' | 'dark')}
                data={[
                  { value: 'light', label: text.light },
                  { value: 'dark', label: text.dark },
                ]}
              />
            </div>
          </div>
        </div>
      </header>
      <div className="app-workspace">
        {hasNavigation && (
          <nav className="app-region app-region-navigation" aria-label={text.navigation}>
            {navigation}
          </nav>
        )}
        <main id="main" className="app-main" tabIndex={-1}>
          {children}
        </main>
        {hasComplementary && (
          <aside className="app-region app-region-complementary" aria-label={text.complementary}>
            {complementary}
          </aside>
        )}
      </div>
      {hasStatusBar && (
        <div className="app-statusbar" role="region" aria-label={text.status}>
          {statusBar}
        </div>
      )}
    </div>
  )
}
