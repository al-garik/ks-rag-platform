import { createContext, useCallback, useContext, useLayoutEffect, useRef, useState } from 'react'
import { createBrowserRouter, Navigate, Outlet, useLocation, useNavigate, useOutletContext } from 'react-router'
import { Button } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { clearProof, clearProofUnless } from './identity/bootstrap'
import type { Endpoint } from './identity/api'
import { useSession } from './identity/session'
import { SetupForm, SignIn } from './identity/Entry'
import { ChangePasswordForm, RedeemForm } from './identity/AccountEntry'
import { AdminUsers } from './people/AdminUsers'
import { AdminLinks, invitationsRoute } from './people/AdminLinks'
import { AdminTeams, teamsRoute } from './people/AdminTeams'
import { EndpointWorkspace, endpointsRoute } from './model-registry/EndpointWorkspace'
import { ModelsWorkspace, modelsRoute } from './model-registry/ModelsWorkspace'
import { useRegistryDetails } from './model-registry/RegistrySplit'
import { PoolWorkspace, modelServicesRoute } from './model-registry/PoolWorkspace'
import { useAdminTask, useUsersLayout, useUsersTask } from './people/users-layout'
import type { Snapshot } from './identity/api'
import { IconButton } from './shared/overlays'
import { Workbench } from './workbench/Workbench'
import { AccountPage, PreferencesPage, type AccountContext } from './identity/AccountSettings'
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
  useLayoutEffect(() => {
    if (session.state.kind === 'ready') clearProof()
    else clearProofUnless(pathname)
  }, [pathname, session.state.kind])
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
  const { state } = useIdentity()
  if (state.kind === 'anonymous') return <Navigate to="/sign-in" replace />
  if (state.kind !== 'ready') return <Waiting />
  return <SignedIn key={state.generation} snapshot={state.snapshot} />
}

// Built-in feature composition belongs at the route/session boundary, not in the shell or the split engine.
function SignedIn({ snapshot }: { snapshot: Snapshot }) {
  const { signOut, activity, saveProfile, profileSaving, verify, reauthenticate, adminCommand, teamChange, linkChange, poolChange, endpointChange, modelConfigChange } = useIdentity()
  const { pathname } = useLocation()
  const { t } = useTranslation()
  const [focused, setFocused] = useState(false)
  const navigate = useNavigate()
  const [addForPool, setAddForPool] = useState<NonNullable<Endpoint['pool']>>()
  const consumeAddForPool = useCallback(() => setAddForPool(undefined), [])
  const [addForEndpoint, setAddForEndpoint] = useState<Endpoint>()
  const consumeAddFor = useCallback(() => setAddForEndpoint(undefined), [])
  const canAdmin = snapshot.account.role === 'admin'
  const users = useUsersTask(canAdmin)
  const teams = useAdminTask(teamsRoute, canAdmin)
  const invitations = useAdminTask(invitationsRoute, canAdmin)
  const activeAdmin = invitations.active ? 'invitations' : teams.active ? 'teams' : users.active ? 'users' : undefined
  const adminActive = !!activeAdmin
  const pools = useAdminTask(modelServicesRoute, canAdmin)
  const endpointActive = pools.active && pathname === endpointsRoute
  const modelsActive = pools.active && pathname === modelsRoute
  const [lastAdmin, rememberAdmin] = useState<'users' | 'teams' | 'invitations'>('users')
  useLayoutEffect(() => {
    if (activeAdmin) rememberAdmin(activeAdmin)
  }, [activeAdmin])
  const adminHref = { users, teams, invitations }[activeAdmin ?? lastAdmin].href
  const layout = useUsersLayout(users.active && !!users.id, focused, () => setFocused(false))
  const poolDetails = useRegistryDetails('pools', focused, () => setFocused(false))
  const endpointDetails = useRegistryDetails('endpoints', focused, () => setFocused(false))
  const modelDetails = useRegistryDetails('models', focused, () => setFocused(false))
  const registryLayout = modelsActive ? modelDetails : endpointActive ? endpointDetails : poolDetails
  const signOutGuard = useRef<(() => void) | null>(null)
  const registerSignOutGuard = useCallback((guard: () => void) => {
    signOutGuard.current = guard
    return () => { if (signOutGuard.current === guard) signOutGuard.current = null }
  }, [])
  const requestSignOut = () => {
    if (signOutGuard.current) signOutGuard.current()
    else void signOut()
  }
  const context = { account: snapshot.account, requestSignOut, signOut, registerSignOutGuard, saveProfile, profileSaving } satisfies AccountContext
  return <Workbench account={context.account} signOut={requestSignOut} profileSaving={profileSaving} activity={activity} focused={focused} setFocused={setFocused}
    activeLinks={[
      { href: '/account', label: 'account', icon: 'account', active: pathname.startsWith('/account') },
      ...(canAdmin ? [{ href: adminHref, label: 'adminNav', icon: 'users', active: adminActive } as const,
        { href: endpointsRoute, label: 'modelServices', icon: 'server', active: pools.active } as const] : []),
    ]}
    explorer={pools.active ? { label: 'modelServices', heading: 'modelServices', links: [
      { href: endpointsRoute, label: 'endpoints', end: true },
      { href: modelsRoute, label: 'modelRegistryTitle', end: true },
      { href: modelServicesRoute, label: 'capacityPools', end: true },
    ] } : adminActive ? { label: 'adminNavigation', heading: 'peopleAccess', links: [
      { href: users.href, label: 'users', icon: 'users' }, { href: teams.href, label: 'teams', icon: 'team' },
      { href: invitations.href, label: 'invitations' },
    ] } : {
      label: 'accountNav', heading: 'account', links: [
        { href: '/account', label: 'myAccount', icon: 'account', end: true },
        { href: '/account/security', label: 'security' }, { href: '/account/preferences', label: 'preferences' },
      ],
    }}
    titleActions={pools.active && registryLayout.hasDetail ? <IconButton icon="detail" label={t(registryLayout.open ? 'registryHideDetails' : 'registryShowDetails')}
      aria-expanded={registryLayout.open} aria-controls={modelsActive ? 'models-inspector' : endpointActive ? 'endpoint-inspector' : 'pool-assignments'}
      onClick={() => { if (registryLayout.open) registryLayout.hide(); else registryLayout.show() }} /> : users.active && users.id && <IconButton icon="detail" label={t(layout.detailOpen ? 'hideUserDetails' : 'showUserDetails')}
      aria-expanded={layout.detailOpen} aria-controls="users-detail" onClick={() => layout.show(!layout.detailOpen)} />}
    resetTaskLayout={users.active ? layout.reset : pools.active ? registryLayout.reset : undefined}>
    {users.mounted && <div hidden={!users.active} className="users-task"><AdminUsers active={users.active} id={users.id} layout={layout}
      snapshot={snapshot} verify={verify} reauthenticate={reauthenticate} command={adminCommand} /></div>}
    {teams.mounted && <div hidden={!teams.active} className="teams-task"><AdminTeams active={teams.active} id={teams.id}
      snapshot={snapshot} verify={verify} reauthenticate={reauthenticate} change={teamChange} /></div>}
    {invitations.mounted && <div hidden={!invitations.active} className="links-task"><AdminLinks active={invitations.active}
      kind={invitations.id === 'recovery' ? 'recovery' : 'invitations'} snapshot={snapshot} verify={verify}
      reauthenticate={reauthenticate} change={linkChange} /></div>}
    {pools.mounted && <div hidden={!pools.active || endpointActive || modelsActive} className="pools-task"><PoolWorkspace layout={poolDetails} active={pools.active && !endpointActive && !modelsActive}
      snapshot={snapshot} verify={verify} reauthenticate={reauthenticate} change={poolChange} onAddEndpoint={(pool) => { setAddForPool(pool); void navigate(endpointsRoute) }} /></div>}
    {pools.mounted && <div hidden={!endpointActive} className="pools-task"><EndpointWorkspace layout={endpointDetails} active={endpointActive}
      snapshot={snapshot} verify={verify} reauthenticate={reauthenticate} change={endpointChange} addFor={addForPool} consumeAddFor={consumeAddForPool} onAddModel={(endpoint) => { setAddForEndpoint(endpoint); void navigate(modelsRoute) }} /></div>}
    {pools.mounted && <div hidden={!modelsActive} className="pools-task"><ModelsWorkspace layout={modelDetails} active={modelsActive}
      snapshot={snapshot} verify={verify} change={modelConfigChange} addFor={addForEndpoint} consumeAddFor={consumeAddFor} /></div>}
    {!adminActive && !pools.active && <div className="settings-workspace" key={pathname}><Outlet context={context} /></div>}
  </Workbench>
}

function AccountRoute() {
  return <AccountPage {...useOutletContext<AccountContext>()} />
}

function AdminRoute() {
  const { pathname } = useLocation()
  const { state } = useIdentity()
  const { t } = useTranslation()
  if (state.kind !== 'ready') return null
  if (state.snapshot.account.role !== 'admin') return <div className="entry-result">
    <Heading focus>{t('adminUnavailable')}</Heading><Callout>{t(pathname === modelServicesRoute ? 'poolDenied' : pathname === modelsRoute ? 'modelDenied' : pathname === endpointsRoute ? 'endpointDenied' : pathname.startsWith(teamsRoute) ? 'teamsDenied' : 'adminDenied')}</Callout>
    <NavButton to="/account">{t('myAccount')}</NavButton>
  </div>
  return null // SignedIn retains the authorized admin tasks independently of the outlet.
}

function Entry({ action }: { action?: 'setup' | 'register' | 'recover' }) {
  const { state, signIn } = useIdentity()
  if (state.kind === 'ready') return <Navigate to="/account" replace />
  if (state.kind !== 'anonymous') return <Waiting />
  return <EntryFrame>{action === 'setup' ? <SetupForm /> : action ? <RedeemForm key={action} action={action} /> :
    <SignIn signIn={signIn} notice={state.notice} />}</EntryFrame>
}

function PasswordRoute() {
  return <ChangePasswordForm changePassword={useIdentity().changePassword} />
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
      { path: 'setup', element: <Entry action="setup" /> },
      { path: 'register', element: <Entry action="register" /> },
      { path: 'recover', element: <Entry action="recover" /> },
      { element: <Protected />, children: [
        { path: 'account', children: [
          { index: true, element: <AccountRoute /> },
          { path: 'preferences', element: <PreferencesPage /> },
          { path: 'security', element: <PasswordRoute /> },
        ] },
        { path: 'admin/users/:id?', element: <AdminRoute /> },
        { path: 'admin/model-services', element: <AdminRoute /> },
        { path: 'admin/model-services/endpoints', element: <AdminRoute /> },
        { path: 'admin/model-services/models', element: <AdminRoute /> },
        { path: 'admin/teams/:id?', element: <AdminRoute /> },
        { path: 'admin/invitations', element: <AdminRoute /> },
        { path: 'admin/invitations/recovery', element: <AdminRoute /> },
      ] },
      { path: '*', element: <Missing /> },
    ],
  }])
}
