import { Button } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { Icon, LanguageSelect, TaskHeading, useAppearance } from '../shared/ui'
import { WorkbenchSelect } from '../shared/controls'
import type { Account, Profile } from './api'
import { ProfileForm } from './ProfileForm'

export type AccountContext = { account: Account; requestSignOut: () => void; signOut: () => Promise<void>; registerSignOutGuard: (guard: () => void) => () => void; saveProfile: (profile: Profile) => Promise<void>; profileSaving: boolean }

export function AccountPage({ account, requestSignOut, signOut, registerSignOutGuard, saveProfile, profileSaving }: AccountContext) {
  const { t } = useTranslation()
  return <>
    <TaskHeading title={t('myAccount')} />
    <dl className="account-identity" aria-label={t('details')}>
      <div><dt>{t('username')}</dt><dd className="canonical-login">{account.login}</dd></div>
      <div><dt>{t('role')}</dt><dd>{t(account.role === 'admin' ? 'adminRole' : 'userRole')}</dd></div>
    </dl>
    <ProfileForm account={account} save={saveProfile} signOut={signOut} registerSignOutGuard={registerSignOutGuard} />
    <section className="settings-section" aria-labelledby="account-session">
      <h2 id="account-session">{t('session')}</h2><p>{t('sessionHelp')}</p>
      <Button className="button secondary" leftSection={<Icon name="exit" />} disabled={profileSaving} onClick={requestSignOut}>{t('signOut')}</Button>
    </section>
  </>
}

export function PreferencesPage() {
  const { t } = useTranslation()
  const { appearance, setAppearance } = useAppearance()
  return <>
    <TaskHeading title={t('preferences')} description={t('localPreferences')} />
    <div className="preference-grid">
      <div className="preference-row">
        <div><label htmlFor="account-language">{t('language')}</label><p id="language-help">{t('languageHelp')}</p></div>
        <LanguageSelect id="account-language" descriptionId="language-help" />
      </div>
      <div className="preference-row">
        <div><label htmlFor="account-appearance">{t('appearance')}</label><p id="appearance-help">{t('themeHelp')}</p></div>
        <WorkbenchSelect id="account-appearance" aria-describedby="appearance-help" value={appearance}
          data={[{ value: 'light', label: t('light') }, { value: 'dark', label: t('dark') }]}
          onChange={(value) => { if (value === 'dark' || value === 'light') setAppearance(value) }} />
      </div>
    </div>
  </>
}
