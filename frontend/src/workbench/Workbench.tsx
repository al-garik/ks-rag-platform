import { useLayoutEffect, useRef, useState, type MouseEvent, type ReactNode } from 'react'
import { Menu } from '@mantine/core'
import { Link, NavLink, useLocation } from 'react-router'
import { useMediaQuery } from '@mantine/hooks'
import { useTranslation } from 'react-i18next'
import type { Account } from '../identity/api'
import { Avatar, accountName } from './Avatar'
import { Brand, Icon, type IconName } from '../shared/ui'
import { FeedbackProvider, IconButton, menuClasses, overlayPortal, WorkbenchDrawer } from '../shared/overlays'
import { OptionalSplit } from './OptionalSplit'
import { usePanelPreference } from './geometry'
import type { Message } from '../shared/locale'

export type NavigationGroup = { label: Message; links: { href: string; label: Message; icon?: IconName; end?: boolean }[] }
const navigationBounds = { min: 196, max: 320, initial: 224 }

export function Workbench({ account, signOut, profileSaving, activity, navigation, focused = false, setFocused, titleActions, resetTaskLayout, children }: {
  account: Account; signOut: () => void; profileSaving: boolean; activity: (trusted: boolean) => void
  navigation: NavigationGroup[]; focused?: boolean; setFocused?: (focused: boolean) => void
  titleActions?: ReactNode; resetTaskLayout?: () => void; children: ReactNode
}) {
  const { t } = useTranslation()
  const { pathname } = useLocation()
  const preference = usePanelPreference('ks-workbench:shell-explorer', navigationBounds, { key: 'ks-workbench:layout', field: 'explorer' })
  const narrow = useMediaQuery('(max-width: 899px)', false, { getInitialValueInEffect: false })
  const [navigationOverlay, setNavigationOverlay] = useState(false)
  const navigationOpen = narrow ? navigationOverlay : !focused && preference.open
  const navigationButton = useRef<HTMLButtonElement>(null)
  const main = useRef<HTMLElement>(null)
  const navigationLabel = t(navigationOpen ? 'hideExplorer' : 'showExplorer')
  const focusDestination = useRef(false)
  useLayoutEffect(() => { setNavigationOverlay(false) }, [pathname, narrow])
  useLayoutEffect(() => {
    if (!navigationOverlay && focusDestination.current) {
      focusDestination.current = false
      const heading = main.current?.querySelector<HTMLElement>('h1[tabindex="-1"]:not([hidden] *)')
      ;(heading ?? main.current)?.focus({ preventScroll: true })
    }
  }, [navigationOverlay, pathname])

  function toggleNavigation() {
    if (narrow) setNavigationOverlay(!navigationOpen)
    else {
      if (focused) setFocused?.(false)
      preference.setOpen(!navigationOpen)
    }
  }
  function closeNavigation() {
    setNavigationOverlay(false)
    navigationButton.current?.focus({ preventScroll: true })
  }
  function followLink(event: MouseEvent<HTMLAnchorElement>) {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
    if (!narrow) { event.currentTarget.focus({ preventScroll: true }); return }
    focusDestination.current = true
    setNavigationOverlay(false)
  }
  function reset() {
    setFocused?.(false)
    setNavigationOverlay(false)
    preference.reset()
    resetTaskLayout?.()
  }
  const nav = <nav id="workbench-explorer" className="workbench-nav" aria-label={t('mainNav')}>
    {navigation.map(({ label, links }) => <div key={label} className="navigation-group" role="group" aria-label={t(label)}>
      <div className="navigation-label" aria-hidden="true">{t(label)}</div>
      {links.map(({ href, label, icon, end }) => <NavLink key={label} to={href} end={end} onClick={followLink}>
        {icon && <Icon name={icon} />}<span>{t(label)}</span>
      </NavLink>)}
    </div>)}
  </nav>

  return <FeedbackProvider><div className="workbench" onClick={(event) => activity(event.nativeEvent.isTrusted)} onKeyDown={(event) => {
    if (!event.repeat && ['Enter', ' ', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'PageUp', 'PageDown'].includes(event.key)) {
      activity(event.nativeEvent.isTrusted)
    }
  }}>
    <a className="skip-link" href="#task" onClick={(event) => { event.preventDefault(); main.current?.focus() }}>{t('skip')}</a>
    <header className="topbar">
      <div className="workbench-brand">
        <IconButton ref={navigationButton} icon={narrow ? 'menu' : 'sidebar'} label={navigationLabel} aria-expanded={navigationOpen}
          aria-controls={!narrow || navigationOpen ? 'workbench-explorer' : undefined} onClick={toggleNavigation} />
        <Brand />
      </div>
      <div className="title-actions" role="group" aria-label={t('layoutControls')}>
        {titleActions}
        {setFocused && <IconButton icon={focused ? 'restore' : 'maximize'} label={t(focused ? 'restoreWorkspace' : 'focusWorkspace')}
          onClick={() => setFocused(!focused)} />}
        {(!narrow || resetTaskLayout) && <Menu position="bottom-end" width="max-content" portalProps={overlayPortal} classNames={menuClasses}
          transitionProps={{ duration: 0 }} withInitialFocusPlaceholder={false} menuItemTabIndex={0} returnFocus>
          <Menu.Target><IconButton icon="layout" label={t('layoutControls')} /></Menu.Target>
          <Menu.Dropdown><Menu.Item onClick={reset}>{t('resetLayout')}</Menu.Item></Menu.Dropdown>
        </Menu>}
        <Menu position="bottom-end" width={220} portalProps={overlayPortal} classNames={menuClasses} transitionProps={{ duration: 0 }} withInitialFocusPlaceholder={false} menuItemTabIndex={0} returnFocus>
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
            <Menu.Item leftSection={<Icon name="exit" />} disabled={profileSaving} onClick={signOut}>{t('signOut')}</Menu.Item>
          </Menu.Dropdown>
        </Menu>
      </div>
    </header>
    <div className="workbench-body">
      <OptionalSplit id="workbench-regions" label="resizeExplorer" side="start" mode={!narrow && navigationOpen ? 'split' : 'primary'}
        bounds={navigationBounds} primaryMin={590} preferred={preference.width} onResize={preference.setWidth}
        secondary={!narrow && <div className="explorer-slot" hidden={!navigationOpen}>{nav}</div>}
        primary={<main id="task" tabIndex={-1} ref={main} className="workspace">{children}</main>} />
    </div>
    {narrow && <WorkbenchDrawer position="left" size="min(320px, 100%)" title={t('mainNav')} closeLabel={t('hideExplorer')}
      opened={navigationOverlay} onClose={closeNavigation} returnFocus={false}>{nav}</WorkbenchDrawer>}
  </div></FeedbackProvider>
}
