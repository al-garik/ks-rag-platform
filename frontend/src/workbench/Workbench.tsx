import { useEffect, useRef, useState, type MouseEvent, type ReactNode } from 'react'
import { Button, Menu, Tooltip } from '@mantine/core'
import { Link, NavLink } from 'react-router'
import { useMediaQuery } from '@mantine/hooks'
import { useTranslation } from 'react-i18next'
import type { Account, Profile } from '../identity/api'
import { Avatar, accountName } from './Avatar'
import { ProfileForm } from './ProfileForm'
import { Brand, Heading, Icon, LanguageSelect, useAppearance, type IconName } from '../shared/ui'
import { FeedbackProvider, IconButton, menuClasses, overlayPortal } from '../shared/overlays'
import { OptionalSplit } from './OptionalSplit'
import { usePanelPreference } from './geometry'
import type { Message } from '../shared/locale'

export type AccountContext = { account: Account; signOut: () => void; saveProfile: (profile: Profile) => Promise<void> }
type ActivityLink = { href: string; label: Message; icon: IconName; active: boolean }
type ExplorerLink = { href: string; label: Message; icon?: IconName; end?: boolean }
type Explorer = { label: Message; heading: Message; links: ExplorerLink[] }
const explorerBounds = { min: 160, max: 400, initial: 200 }

export function Workbench({ account, signOut, activity, activeLinks, explorer, focused, setFocused, titleActions, resetTaskLayout, children }: {
  account: Account; signOut: () => void; activity: (trusted: boolean) => void
  activeLinks: ActivityLink[]; explorer: Explorer; focused: boolean; setFocused: (focused: boolean) => void
  titleActions?: ReactNode; resetTaskLayout?: () => void; children: ReactNode
}) {
  const { t } = useTranslation()
  const preference = usePanelPreference('ks-workbench:shell-explorer', explorerBounds, { key: 'ks-workbench:layout', field: 'explorer' })
  const narrow = useMediaQuery('(max-width: 899px)', false, { getInitialValueInEffect: false })
  const [navigationOverlay, setNavigationOverlay] = useState(false)
  const explorerOpen = !focused && (narrow ? navigationOverlay : preference.open)
  const explorerButton = useRef<HTMLButtonElement>(null)
  const main = useRef<HTMLElement>(null)
  const explorerLabel = t(explorerOpen ? 'hideExplorer' : 'showExplorer')
  useEffect(() => { if (!narrow) setNavigationOverlay(false) }, [narrow])
  function toggleExplorer() {
    if (focused) setFocused(false)
    if (narrow) setNavigationOverlay(!explorerOpen)
    else preference.setOpen(!explorerOpen)
  }
  function toggleActive(event: MouseEvent<HTMLAnchorElement>, active: boolean) {
    if (!active || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
    event.preventDefault()
    toggleExplorer()
  }
  function closeExplorer() {
    toggleExplorer()
    explorerButton.current?.focus({ preventScroll: true })
  }
  function navigateExplorer() {
    if (narrow) {
      setNavigationOverlay(false)
      main.current?.focus({ preventScroll: true })
    }
  }
  function reset() {
    setFocused(false)
    setNavigationOverlay(false)
    preference.reset()
    resetTaskLayout?.()
  }
  return <FeedbackProvider><div className="workbench" data-narrow={narrow} onClick={(event) => activity(event.nativeEvent.isTrusted)} onKeyDown={(event) => {
    if (!event.repeat && ['Enter', ' ', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'PageUp', 'PageDown'].includes(event.key)) {
      activity(event.nativeEvent.isTrusted)
    }
  }}>
    <a className="skip-link" href="#task">{t('skip')}</a>
    <header className="topbar">
      <Brand />
      <div className="title-actions" role="group" aria-label={t('layoutControls')}>
        <IconButton ref={explorerButton} icon="sidebar" label={explorerLabel} aria-expanded={explorerOpen} aria-controls="workbench-explorer" onClick={toggleExplorer} />
        {titleActions}
        <IconButton icon={focused ? 'restore' : 'maximize'} label={t(focused ? 'restoreWorkspace' : 'focusWorkspace')}
          onClick={() => setFocused(!focused)} />
        <Menu position="bottom-end" width="max-content" portalProps={overlayPortal} classNames={menuClasses} transitionProps={{ duration: 0 }} withInitialFocusPlaceholder={false} menuItemTabIndex={0}>
          <Menu.Target><IconButton icon="layout" label={t('layoutControls')} /></Menu.Target>
          <Menu.Dropdown><Menu.Item onClick={reset}>{t('resetLayout')}</Menu.Item></Menu.Dropdown>
        </Menu>
      </div>
      <Menu position="bottom-end" width={220} portalProps={overlayPortal} classNames={menuClasses} transitionProps={{ duration: 0 }} withInitialFocusPlaceholder={false} menuItemTabIndex={0}>
        <Menu.Target>
          <button type="button" className="account-trigger" aria-label={`${t('openAccountMenu')}: ${accountName(account)}`}>
            <Avatar account={account} />
            <bdi className="trigger-name">{accountName(account)}</bdi><Icon name="chevron" />
          </button>
        </Menu.Target>
        <Menu.Dropdown>
          <Menu.Item component={Link} to="/account">{t('myAccount')}</Menu.Item>
          <Menu.Item component={Link} to="/account/security">{t('security')}</Menu.Item>
          <Menu.Item component={Link} to="/account/preferences">{t('preferences')}</Menu.Item>
          <Menu.Divider />
          <Menu.Item leftSection={<Icon name="exit" />} onClick={signOut}>{t('signOut')}</Menu.Item>
        </Menu.Dropdown>
      </Menu>
    </header>
    <div className="workbench-body">
      <nav className="activity-rail" aria-label={t('mainNav')}>
        {activeLinks.map(({ href, label, icon, active }) => <Tooltip key={label} label={t(label)} position="right"
          events={{ hover: true, focus: true, touch: false }} portalProps={overlayPortal} classNames={{ tooltip: 'workbench-tooltip' }} transitionProps={{ duration: 0 }}>
          <Link to={href} className={`rail-link${active ? ' active' : ''}`} aria-label={t(label)} aria-current={active ? 'true' : undefined}
            aria-controls={active ? 'workbench-explorer' : undefined} aria-expanded={active ? explorerOpen : undefined}
            onClick={(event) => toggleActive(event, active)}><Icon name={icon} /></Link>
        </Tooltip>)}
      </nav>
      <OptionalSplit id="workbench-regions" label="resizeExplorer" side="start" mode={!narrow && explorerOpen ? 'split' : 'primary'}
        bounds={explorerBounds} primaryMin={600} preferred={preference.width} onResize={preference.setWidth} className="workbench-regions"
        secondary={<div className="explorer-slot" hidden={!explorerOpen}>
          <nav id="workbench-explorer" className="account-explorer" aria-label={t(explorer.label)} onKeyDown={(event) => {
            if (narrow && event.key === 'Escape') { event.preventDefault(); closeExplorer() }
          }}>
            <header className="panel-heading"><h2>{t(explorer.heading)}</h2>
              <IconButton icon="close" label={t('hideExplorer')} onClick={closeExplorer} />
            </header>
            <div className="explorer-items">
              {explorer.links.map(({ href, icon, label, end }) => <NavLink key={href} to={href} end={end} onClick={navigateExplorer}>
                {icon && <Icon name={icon} />}{t(label)}
              </NavLink>)}
            </div>
          </nav>
        </div>}
        primary={<main id="task" tabIndex={-1} ref={main} className="workspace">{children}</main>} />
    </div>
    <footer className="statusbar">
      <span className="session-status"><Icon name="check" />{t('signedIn')}</span>
      {import.meta.env.DEV && <span>{t(import.meta.env.MODE === 'test' ? 'isolated' : 'development')}</span>}
    </footer>
  </div></FeedbackProvider>
}

export function AccountPage({ account, signOut, saveProfile }: AccountContext) {
  const { t } = useTranslation()
  return <>
    <header className="task-heading"><Heading focus>{t('myAccount')}</Heading><p>{t('accountIntro')}</p></header>
    <section className="task-section" aria-labelledby="account-details">
      <h2 id="account-details">{t('details')}</h2>
      <dl className="detail-grid">
        <dt>{t('username')}</dt><dd className="canonical-login">{account.login}</dd>
        <dt>{t('role')}</dt><dd>{t(account.role === 'admin' ? 'adminRole' : 'userRole')}</dd>
      </dl>
    </section>
    <ProfileForm account={account} save={saveProfile} />
    <section className="task-section" aria-labelledby="account-session">
      <h2 id="account-session">{t('session')}</h2><p>{t('sessionHelp')}</p>
      <Button className="button secondary" leftSection={<Icon name="exit" />} onClick={signOut}>{t('signOut')}</Button>
    </section>
  </>
}

export function PreferencesPage() {
  const { t } = useTranslation()
  const { appearance, setAppearance } = useAppearance()
  return <>
    <header className="task-heading"><Heading focus>{t('preferences')}</Heading><p>{t('prefsIntro')}</p></header>
    <div className="preference-grid">
      <div className="preference-row">
        <div><label htmlFor="account-language">{t('language')}</label><p>{t('languageHelp')}</p></div>
        <LanguageSelect id="account-language" />
      </div>
      <div className="preference-row">
        <div><label htmlFor="account-appearance">{t('appearance')}</label><p>{t('themeHelp')}</p></div>
        <select className="select" id="account-appearance" value={appearance} onChange={(event) => setAppearance(event.currentTarget.value === 'dark' ? 'dark' : 'light')}>
          <option value="light">{t('light')}</option><option value="dark">{t('dark')}</option>
        </select>
      </div>
    </div>
    <p className="local-note">{t('localPreferences')}</p>
  </>
}
