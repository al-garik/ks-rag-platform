import { createContext, useContext, useLayoutEffect } from 'react'
import { createBrowserRouter, Navigate, Outlet, useLocation, useOutletContext } from 'react-router'
import { Button } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { clearProof } from './identity/bootstrap'
import { useSession } from './identity/session'
import { SetupForm, SignIn } from './identity/Entry'
import { AccountPage, PreferencesPage, Workbench, type AccountContext } from './workbench/Workbench'
import { Callout, EntryFrame, Heading, NavButton, PreferencesProvider } from './shared/ui'

const Session = createContext<ReturnType<typeof useSession> | null>(null)
function useIdentity() {
  const value = useContext(Session)
  if (!value) throw new Error('Identity provider missing')
  return value
}

function Root() {
  const session = useSession()
  const { pathname } = useLocation()
  useLayoutEffect(() => { if (pathname !== '/setup' || session.state.kind === 'ready') clearProof() }, [pathname, session.state.kind])
  return <PreferencesProvider><Session.Provider value={session}><Outlet /></Session.Provider></PreferencesProvider>
}

function Waiting() {
  const { state, verify } = useIdentity()
  const { t } = useTranslation()
  return <EntryFrame>{state.kind === 'unavailable' ? <div className="entry-result">
    <Heading focus>{t(state.logoutUnconfirmed ? 'logoutUnconfirmed' : 'unavailable')}</Heading>
    <Callout>{t(state.logoutUnconfirmed ? 'logoutHelp' : 'unavailableBody')}</Callout>
    <Button className="button primary" onClick={() => { void verify() }}>{t('retry')}</Button>
  </div> : <p className="pending-text" role="status">{t(state.kind === 'checking' && state.signingOut ? 'signingOut' : 'checking')}</p>}</EntryFrame>
}

function Protected() {
  const { state, signOut, activity } = useIdentity()
  if (state.kind === 'anonymous') return <Navigate to="/sign-in" replace />
  if (state.kind !== 'ready') return <Waiting />
  return <Workbench account={state.snapshot.account} signOut={() => { void signOut() }} activity={activity} />
}

function AccountRoute() {
  return <AccountPage {...useOutletContext<AccountContext>()} />
}

function Entry({ setup = false }: { setup?: boolean }) {
  const { state, signIn } = useIdentity()
  if (state.kind === 'ready') return <Navigate to="/account" replace />
  if (state.kind !== 'anonymous') return <Waiting />
  return <EntryFrame>{setup ? <SetupForm /> : <SignIn signIn={signIn} notice={state.notice} />}</EntryFrame>
}

function Missing() {
  const { t } = useTranslation()
  return <EntryFrame><div className="entry-result"><Heading focus>{t('notFound')}</Heading><p>{t('notFoundHelp')}</p>
    <NavButton to="/account">{t('account')}</NavButton></div></EntryFrame>
}

function RouteError() {
  const { t } = useTranslation()
  return <PreferencesProvider><EntryFrame><div className="entry-result"><Heading focus>{t('routeError')}</Heading>
    <Button className="button primary" onClick={() => location.reload()}>{t('reload')}</Button></div></EntryFrame></PreferencesProvider>
}

export function createRouter() {
  return createBrowserRouter([{
    element: <Root />, errorElement: <RouteError />, children: [
      { index: true, element: <Navigate to="/account" replace /> },
      { path: 'sign-in', element: <Entry /> },
      { path: 'setup', element: <Entry setup /> },
      { path: 'account', element: <Protected />, children: [
        { index: true, element: <AccountRoute /> },
        { path: 'preferences', element: <PreferencesPage /> },
      ] },
      { path: '*', element: <Missing /> },
    ],
  }])
}
