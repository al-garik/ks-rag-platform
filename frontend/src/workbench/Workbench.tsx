import { useLayoutEffect, useRef, useState, type MouseEvent, type ReactNode } from 'react'
import { Button, Menu, Tooltip } from '@mantine/core'
import { Link, NavLink, Outlet, useLocation, useMatch } from 'react-router'
import { useTranslation } from 'react-i18next'
import type { Account, Profile } from '../identity/api'
import { Avatar, accountName } from './Avatar'
import { ProfileForm } from './ProfileForm'
import { Brand, Heading, Icon, LanguageSelect, useAppearance } from '../shared/ui'
import { FeedbackProvider, IconButton, menuClasses, overlayPortal } from '../shared/overlays'
import { RegionLayout, ResizeHandle, regionSize, useRegionLayout } from './layout'

export type AccountContext = { account: Account; signOut: () => void; saveProfile: (profile: Profile) => Promise<void> }
export const usersRoute = '/admin/users'

export function Workbench({ account, signOut, activity, saveProfile, renderUsers }: AccountContext & {
  activity: (trusted: boolean) => void
  renderUsers: (active: boolean, id: string | undefined) => ReactNode
}) {
  const { t } = useTranslation()
  const { pathname } = useLocation()
  const usersMatch = useMatch(`${usersRoute}/:id?`)
  const canAdmin = account.role === 'admin'
  const admin = !!usersMatch && canAdmin
  // Keep the actual Users task mounted while an authorized user visits Account.
  // Protected keys this entire session tree on actor/authority changes.
  const [lastUsers, rememberUsers] = useState<{ id?: string }>()
  const id = admin ? usersMatch.params.id : lastUsers?.id
  useLayoutEffect(() => { if (admin) rememberUsers({ id }) }, [admin, id])
  const usersHref = id ? `${usersRoute}/${id}` : usersRoute
  const layout = useRegionLayout(admin && !!id)
  const explorerButton = useRef<HTMLButtonElement>(null)
  const main = useRef<HTMLElement>(null)
  const accountNav = pathname.startsWith('/account')
  const activeTitle = usersMatch ? t('users') : pathname === '/account/preferences' ? t('preferences') : pathname === '/account/security' ? t('security') : t('myAccount')
  const explorerLabel = t(layout.explorerOpen ? 'hideExplorer' : 'showExplorer')
  function toggleActive(event: MouseEvent<HTMLAnchorElement>, active: boolean) {
    if (!active || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
    event.preventDefault()
    layout.toggleExplorer()
  }
  function closeExplorer() {
    layout.toggleExplorer()
    explorerButton.current?.focus({ preventScroll: true })
  }
  function navigateExplorer() {
    if (layout.narrow) {
      layout.closeNavigationOverlay()
      main.current?.focus({ preventScroll: true })
    }
  }
  return <RegionLayout.Provider value={layout}><FeedbackProvider><div className="workbench" data-narrow={layout.narrow} onClick={(event) => activity(event.nativeEvent.isTrusted)} onKeyDown={(event) => {
    if (!event.repeat && ['Enter', ' ', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'PageUp', 'PageDown'].includes(event.key)) {
      activity(event.nativeEvent.isTrusted)
    }
  }}>
    <a className="skip-link" href="#task">{t('skip')}</a>
    <header className="topbar">
      <Brand />
      <div className="title-actions" role="group" aria-label={t('layoutControls')}>
        <IconButton ref={explorerButton} icon="sidebar" label={explorerLabel} aria-expanded={layout.explorerOpen} aria-controls="workbench-explorer" onClick={layout.toggleExplorer} />
        {admin && id && <IconButton icon="detail" label={t(layout.detailOpen ? 'hideUserDetails' : 'showUserDetails')}
          aria-expanded={layout.detailOpen} aria-controls="users-detail" onClick={() => layout.setDetail(!layout.detailOpen)} />}
        <IconButton icon={layout.focused ? 'restore' : 'maximize'} label={t(layout.focused ? 'restoreWorkspace' : 'focusWorkspace')}
          onClick={layout.toggleFocus} />
        <Menu position="bottom-end" width="max-content" portalProps={overlayPortal} classNames={menuClasses} transitionProps={{ duration: 0 }} withInitialFocusPlaceholder={false} menuItemTabIndex={0}>
          <Menu.Target><IconButton icon="layout" label={t('layoutControls')} /></Menu.Target>
          <Menu.Dropdown><Menu.Item onClick={layout.reset}>{t('resetLayout')}</Menu.Item></Menu.Dropdown>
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
    <div className="workbench-body" data-explorer={layout.explorerOpen} style={regionSize(layout.explorerWidth)}>
      <nav className="activity-rail" aria-label={t('mainNav')}>
        <Tooltip label={t('account')} position="right" events={{ hover: true, focus: true, touch: false }} portalProps={overlayPortal} classNames={{ tooltip: 'workbench-tooltip' }} transitionProps={{ duration: 0 }}>
          <NavLink to="/account" className="rail-link" aria-label={t('account')} aria-controls={accountNav ? 'workbench-explorer' : undefined}
            aria-expanded={accountNav ? layout.explorerOpen : undefined} onClick={(event) => toggleActive(event, accountNav)}><Icon name="account" /></NavLink>
        </Tooltip>
        {canAdmin && <Tooltip label={t('adminNav')} position="right" events={{ hover: true, focus: true, touch: false }} portalProps={overlayPortal} classNames={{ tooltip: 'workbench-tooltip' }} transitionProps={{ duration: 0 }}>
          <NavLink to={usersHref} className={`rail-link${admin ? ' active' : ''}`} aria-label={t('adminNav')} aria-controls={admin ? 'workbench-explorer' : undefined}
            aria-expanded={admin ? layout.explorerOpen : undefined} onClick={(event) => toggleActive(event, admin)}><Icon name="users" /></NavLink>
        </Tooltip>}
      </nav>
      <div className="explorer-slot" hidden={!layout.explorerOpen}>
        <nav id="workbench-explorer" className="account-explorer" aria-label={t(admin ? 'adminNavigation' : 'accountNav')} onKeyDown={(event) => {
          if (layout.narrow && event.key === 'Escape') { event.preventDefault(); closeExplorer() }
        }}>
          <header className="panel-heading"><h2>{t(admin ? 'peopleAccess' : 'account')}</h2>
            <IconButton icon="close" label={t('hideExplorer')} onClick={closeExplorer} />
          </header>
          <div className="explorer-items">
            {admin ? <NavLink to={usersHref} onClick={navigateExplorer}><Icon name="users" />{t('users')}</NavLink> : <>
              <NavLink to="/account" end onClick={navigateExplorer}><Icon name="account" />{t('myAccount')}</NavLink>
              <NavLink to="/account/security" onClick={navigateExplorer}>{t('security')}</NavLink>
              <NavLink to="/account/preferences" onClick={navigateExplorer}>{t('preferences')}</NavLink>
            </>}
          </div>
        </nav>
        {!layout.narrow && <ResizeHandle region="explorer" controls="workbench-explorer" label="resizeExplorer" />}
      </div>
      <main id="task" tabIndex={-1} ref={main} className={`workspace${admin ? ' workspace-users' : ''}`}>
        {canAdmin && (admin || lastUsers) && <div hidden={!admin} className="users-task">{renderUsers(admin, id)}</div>}
        {!admin && <>
          <div className="task-path"><span>{t('account')}</span><Icon name="chevronRight" /><span>{activeTitle}</span></div>
          <div className="task-content" key={pathname}><Outlet context={{ account, signOut, saveProfile } satisfies AccountContext} /></div>
        </>}
      </main>
    </div>
    <footer className="statusbar">
      <span className="session-status"><Icon name="check" />{t('signedIn')}</span>
      {import.meta.env.DEV && <span>{t(import.meta.env.MODE === 'test' ? 'isolated' : 'development')}</span>}
    </footer>
  </div></FeedbackProvider></RegionLayout.Provider>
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
