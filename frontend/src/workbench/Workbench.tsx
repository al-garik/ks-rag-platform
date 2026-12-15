import { Button, Menu } from '@mantine/core'
import { Link, NavLink, Outlet, useLocation } from 'react-router'
import { useTranslation } from 'react-i18next'
import type { Account, Profile } from '../identity/api'
import { Avatar, accountName } from './Avatar'
import { ProfileForm } from './ProfileForm'
import { Brand, Heading, Icon, LanguageSelect, useAppearance } from '../shared/ui'

export type AccountContext = { account: Account; signOut: () => void; saveProfile: (profile: Profile) => Promise<void> }

export function Workbench({ account, signOut, activity, saveProfile }: AccountContext & { activity: (trusted: boolean) => void }) {
  const { t } = useTranslation()
  const { pathname } = useLocation()
  const adminRoute = pathname.startsWith('/admin/users')
  const canAdmin = account.role === 'admin'
  const admin = adminRoute && canAdmin
  const activeTitle = adminRoute ? t('users') : pathname === '/account/preferences' ? t('preferences') : pathname === '/account/security' ? t('security') : t('myAccount')
  return <div className="workbench" onClick={(event) => activity(event.nativeEvent.isTrusted)} onKeyDown={(event) => {
    if (!event.repeat && ['Enter', ' ', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'PageUp', 'PageDown'].includes(event.key)) {
      activity(event.nativeEvent.isTrusted)
    }
  }}>
    <a className="skip-link" href="#task">{t('skip')}</a>
    <header className="topbar">
      <Brand />
      <Menu withinPortal={false} position="bottom-end" width={220} shadow="sm" classNames={{ dropdown: 'account-menu', item: 'menu-item', divider: 'menu-divider' }}>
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
    <div className={`workbench-body${canAdmin ? ' can-admin' : ''}`}>
      <nav className="activity-rail" aria-label={t('mainNav')}>
        <NavLink to="/account" className="rail-link"><Icon name="account" />{t('account')}</NavLink>
        {canAdmin && <NavLink to="/admin/users" className="rail-link"><Icon name="users" />{t('adminNav')}</NavLink>}
      </nav>
      <nav className="account-explorer" aria-label={t(admin ? 'adminNavigation' : 'accountNav')}>
        {admin ? <><h2>{t('peopleAccess')}</h2><NavLink to="/admin/users">{t('users')}</NavLink></> : <>
          <h2>{t('account')}</h2>
          <NavLink to="/account" end>{t('myAccount')}</NavLink>
          <NavLink to="/account/security">{t('security')}</NavLink>
          <NavLink to="/account/preferences">{t('preferences')}</NavLink>
        </>}
      </nav>
      <main id="task" tabIndex={-1} className="workspace">
        <div className="task-path"><span>{t(admin ? 'administration' : 'account')}</span><Icon name="chevronRight" /><span>{activeTitle}</span></div>
        <div className={`task-content${admin ? ' admin-task' : ''}`} key={admin ? 'admin-users' : pathname}><Outlet context={{ account, signOut, saveProfile } satisfies AccountContext} /></div>
      </main>
    </div>
    <footer className="statusbar">
      <span className="session-status"><Icon name="check" />{t('signedIn')}</span>
      {import.meta.env.DEV && <span>{t(import.meta.env.MODE === 'test' ? 'isolated' : 'development')}</span>}
    </footer>
  </div>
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
