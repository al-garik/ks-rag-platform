import { useCallback, useEffect, useRef, useState } from 'react'
import { identity, IdentityError, type AdminCommand, type Credentials, type EndpointChange, type LinkChange, type ModelConfigChange, type PasswordChange, type PoolChange, type Profile, type Snapshot, type TeamChange } from './api'

export type Notice = 'sessionEnded' | 'signedOut' | 'sessionNotEstablished' | 'passwordChanged' | 'passwordChangeUnconfirmed'
type State =
  | { kind: 'checking'; signingOut?: boolean }
  | { kind: 'anonymous'; notice?: Notice }
  | { kind: 'ready'; snapshot: Snapshot; generation: number }
  | { kind: 'unavailable'; logoutUnconfirmed?: boolean }

const OBSERVE_MS = 20_000
const ACTIVITY_MS = 15_000

export function useSession() {
  const [state, setState] = useState<State>({ kind: 'checking' })
  const [profileSaving, setProfileSaving] = useState(false)
  const current = useRef<State>(state)
  const check = useRef<AbortController | null>(null)
  const touch = useRef<AbortController | null>(null)
  const mutation = useRef(false)
  const invalidated = useRef(false)
  const loginAccepted = useRef(false)
  const passwordUnconfirmed = useRef(false)
  const channel = useRef<BroadcastChannel | null>(null)
  const lastTouch = useRef(-Infinity)
  const generation = useRef(0)
  const wasSignedIn = useRef(false)
  const stillMounted = useRef(false)

  const apply = useCallback((next: State) => {
    current.current = next
    setState(next)
  }, [])

  const stopReads = useCallback(() => {
    check.current?.abort()
    touch.current?.abort()
    check.current = touch.current = null
  }, [])

  const verify = useCallback(async (conceal = false, rotation?: string) => {
    if (!stillMounted.current) return
    if (mutation.current) {
      if (conceal) invalidated.current = true
      return
    }
    if (conceal) {
      stopReads()
      apply({ kind: 'checking' })
    } else if (check.current) return
    const controller = new AbortController()
    check.current = controller
    try {
      const value = await identity.account(controller.signal)
      if (controller.signal.aborted) return
      if (current.current.kind !== 'ready' || (current.current.snapshot.csrf !== value.csrf && rotation !== value.csrf)
          || current.current.snapshot.account.id !== value.account.id
          || current.current.snapshot.account.role !== value.account.role) {
        lastTouch.current = -Infinity
        generation.current++
      }
      loginAccepted.current = false
      wasSignedIn.current = true
      apply({ kind: 'ready', snapshot: value, generation: generation.current })
    } catch (error) {
      if (controller.signal.aborted) return
      if (error instanceof IdentityError && error.kind === 'unauthenticated') {
        const previous = current.current
        const notice = loginAccepted.current ? 'sessionNotEstablished'
          : passwordUnconfirmed.current ? 'passwordChangeUnconfirmed' : previous.kind === 'anonymous' ? previous.notice : wasSignedIn.current ? 'sessionEnded' : undefined
        loginAccepted.current = false
        passwordUnconfirmed.current = false
        wasSignedIn.current = false
        apply({ kind: 'anonymous', notice })
      } else {
        apply({ kind: 'unavailable' })
      }
    } finally {
      if (check.current === controller) {
        check.current = null
        if (!document.hidden) delete document.documentElement.dataset.sessionHidden
      }
    }
  }, [apply, stopReads])

  useEffect(() => {
    stillMounted.current = true
    void verify()
    // Cross-tab messages are only invalidation hints. Always consult current server authority.
    let bus: BroadcastChannel | null = null
    try { bus = new BroadcastChannel('ks-workbench-session') } catch { /* focus/poll fallback */ }
    channel.current = bus
    if (bus) bus.onmessage = (event) => { void verify(event.data !== 'profile-changed') }
    const hide = () => {
      document.documentElement.dataset.sessionHidden = ''
      stopReads()
    }
    const restore = () => {
      if (current.current.kind !== 'unavailable' || !current.current.logoutUnconfirmed) void verify()
    }
    const visibility = () => { if (document.hidden) hide(); else restore() }
    window.addEventListener('focus', restore)
    window.addEventListener('online', restore)
    window.addEventListener('pagehide', hide)
    window.addEventListener('pageshow', restore)
    document.addEventListener('visibilitychange', visibility)
    const timer = window.setInterval(() => {
      // Passive checks never call the activity endpoint, including in an idle visible tab.
      if (!document.hidden && current.current.kind === 'ready') void verify()
    }, OBSERVE_MS)
    return () => {
      stillMounted.current = false
      stopReads()
      channel.current = null
      bus?.close()
      window.clearInterval(timer)
      window.removeEventListener('focus', restore)
      window.removeEventListener('online', restore)
      window.removeEventListener('pagehide', hide)
      window.removeEventListener('pageshow', restore)
      document.removeEventListener('visibilitychange', visibility)
    }
  }, [stopReads, verify])

  const signIn = useCallback(async (credentials: Credentials) => {
    if (mutation.current) throw new IdentityError('unavailable')
    mutation.current = true
    stopReads()
    try {
      await identity.login(credentials)
      passwordUnconfirmed.current = false
      loginAccepted.current = true
      channel.current?.postMessage('changed')
    } finally {
      mutation.current = false
      const reconcile = invalidated.current
      invalidated.current = false
      // Always recheck the cookie that actually won, even after a failed login if another tab changed it.
      if (loginAccepted.current || reconcile) await verify(reconcile)
    }
  }, [stopReads, verify])

  const signOut = useCallback(async () => {
    if (mutation.current || current.current.kind !== 'ready') return
    const { csrf } = current.current.snapshot
    mutation.current = true
    stopReads()
    apply({ kind: 'checking', signingOut: true })
    let reconcile = false
    try {
      await identity.logout(csrf)
      wasSignedIn.current = false
      channel.current?.postMessage('changed')
      apply({ kind: 'anonymous', notice: 'signedOut' })
      if (!document.hidden) delete document.documentElement.dataset.sessionHidden
      reconcile = invalidated.current
    } catch (error) {
      if (error instanceof IdentityError && error.kind === 'unauthenticated') reconcile = true
      else {
        channel.current?.postMessage('changed')
        apply({ kind: 'unavailable', logoutUnconfirmed: true })
      }
    } finally {
      mutation.current = false
      invalidated.current = false
      if (reconcile) await verify()
    }
  }, [apply, stopReads, verify])

  const saveProfile = useCallback(async (body: Profile) => {
    const previous = current.current
    if (mutation.current || previous.kind !== 'ready') throw new IdentityError('unavailable')
    const { csrf } = previous.snapshot
    mutation.current = true
    setProfileSaving(true)
    stopReads()
    let reconcile = false
    try {
      await identity.saveProfile(body, csrf)
      reconcile = true
      channel.current?.postMessage('profile-changed')
    } catch (error) {
      reconcile = error instanceof IdentityError && error.kind === 'unauthenticated'
      throw error
    } finally {
      mutation.current = false
      const conceal = invalidated.current
      invalidated.current = false
      try {
        if (reconcile || conceal) await verify(conceal)
      } finally {
        setProfileSaving(false)
      }
    }
    // A confirmed POST is not permission to finish a UI task for a different or unverified actor.
    const confirmed = current.current
    if (confirmed === previous || confirmed.kind !== 'ready' || confirmed.generation !== previous.generation) {
      throw new IdentityError('unavailable')
    }
  }, [stopReads, verify])

  const reauthenticate = useCallback(async (password: string) => {
    const previous = current.current
    if (mutation.current || previous.kind !== 'ready') throw new IdentityError('unavailable')
    mutation.current = true
    stopReads()
    let rotation: string | undefined
    try {
      rotation = await identity.reauthenticate(password, previous.snapshot.csrf)
      channel.current?.postMessage('changed')
    } finally {
      mutation.current = false
      const conceal = invalidated.current && !rotation
      invalidated.current = false
      // Only a guarded read of the cookie actually retained may supply profile
      // and current role. Preserve this modal only for the expected rotation.
      await verify(conceal, rotation)
    }
  }, [stopReads, verify])

  const adminCommand = useCallback(async (id: string, command: AdminCommand, version: string) => {
    if (mutation.current || current.current.kind !== 'ready') throw new IdentityError('unavailable')
    const { account, csrf } = current.current.snapshot
    mutation.current = true
    stopReads()
    let reconcile = false
    try {
      await identity.adminCommand(id, command, version, csrf)
      reconcile = id === account.id
      if (reconcile) channel.current?.postMessage('changed')
    } catch (error) {
      reconcile = id === account.id || (error instanceof IdentityError && (error.kind === 'unauthenticated' || error.kind === 'invalid'))
      throw error
    } finally {
      mutation.current = false
      const conceal = invalidated.current
      invalidated.current = false
      if (reconcile || conceal) await verify(conceal)
    }
  }, [stopReads, verify])

  const teamChange = useCallback(async (change: TeamChange) => {
    const previous = current.current
    if (mutation.current || previous.kind !== 'ready' || previous.snapshot.account.role !== 'admin') throw new IdentityError('unavailable')
    mutation.current = true
    stopReads()
    let reconcile = false
    let id: string
    try {
      id = await identity.teamChange(change, previous.snapshot.csrf)
    } catch (error) {
      reconcile = error instanceof IdentityError && (error.kind === 'unauthenticated' || error.kind === 'invalid')
      throw error
    } finally {
      mutation.current = false
      const conceal = invalidated.current
      invalidated.current = false
      if (reconcile || conceal) await verify(conceal)
    }
    if (current.current.kind !== 'ready' || current.current.generation !== previous.generation) throw new IdentityError('unavailable')
    return id
  }, [stopReads, verify])

  const linkChange = useCallback(async (change: LinkChange) => {
    const previous = current.current
    if (mutation.current || previous.kind !== 'ready' || previous.snapshot.account.role !== 'admin') throw new IdentityError('unavailable')
    mutation.current = true
    stopReads()
    let reconcile = false
    let receipt
    try {
      receipt = await identity.linkChange(change, previous.snapshot.csrf)
    } catch (error) {
      reconcile = error instanceof IdentityError && (error.kind === 'unauthenticated' || error.kind === 'invalid')
      throw error
    } finally {
      mutation.current = false
      const conceal = invalidated.current
      invalidated.current = false
      if (reconcile || conceal) await verify(conceal)
    }
    if (current.current.kind !== 'ready' || current.current.generation !== previous.generation) throw new IdentityError('unavailable')
    return receipt
  }, [stopReads, verify])

  const registryChange = useCallback(async <T,>(command: (csrf: string) => Promise<T>) => {
    const previous = current.current
    if (mutation.current || previous.kind !== 'ready' || previous.snapshot.account.role !== 'admin') throw new IdentityError('unavailable')
    mutation.current = true
    stopReads()
    let reconcile = false
    let receipt: T
    try {
      receipt = await command(previous.snapshot.csrf)
    } catch (error) {
      reconcile = error instanceof IdentityError && (error.kind === 'unauthenticated' || error.kind === 'denied')
      throw error
    } finally {
      mutation.current = false
      const conceal = invalidated.current
      invalidated.current = false
      if (reconcile || conceal) await verify(conceal)
    }
    if (current.current.kind !== 'ready' || current.current.generation !== previous.generation) throw new IdentityError('unavailable')
    return receipt
  }, [stopReads, verify])

  const poolChange = useCallback((change: PoolChange) => registryChange((csrf) => identity.poolChange(change, csrf)), [registryChange])
  const endpointChange = useCallback((change: EndpointChange) => registryChange((csrf) => identity.endpointChange(change, csrf)), [registryChange])

  const modelConfigChange = useCallback((change: ModelConfigChange) => registryChange((csrf) => identity.modelConfigChange(change, csrf)), [registryChange])

  const changePassword = useCallback(async (body: PasswordChange) => {
    if (mutation.current || current.current.kind !== 'ready') throw new IdentityError('unavailable')
    const { csrf } = current.current.snapshot
    mutation.current = true
    stopReads()
    let reconcile = false
    try {
      await identity.changePassword(body, csrf)
      passwordUnconfirmed.current = false
      wasSignedIn.current = false
      channel.current?.postMessage('changed')
      apply({ kind: 'anonymous', notice: 'passwordChanged' })
      if (!document.hidden) delete document.documentElement.dataset.sessionHidden
    } catch (error) {
      const kind = error instanceof IdentityError ? error.kind : 'unavailable'
      passwordUnconfirmed.current = kind === 'unavailable'
      reconcile = passwordUnconfirmed.current || kind === 'unauthenticated' || invalidated.current
      if (reconcile) channel.current?.postMessage('changed')
      throw error
    } finally {
      mutation.current = false
      invalidated.current = false
      if (reconcile) await verify()
    }
  }, [apply, stopReads, verify])

  const activity = useCallback((trusted: boolean) => {
    if (!trusted || document.hidden || Object.hasOwn(document.documentElement.dataset, 'sessionHidden')
        || mutation.current || current.current.kind !== 'ready' || touch.current
        || performance.now() - lastTouch.current < ACTIVITY_MS) return
    lastTouch.current = performance.now()
    const controller = new AbortController()
    touch.current = controller
    const { csrf } = current.current.snapshot
    void identity.activity(csrf, controller.signal).catch(() => {
      if (!controller.signal.aborted && current.current.kind === 'ready'
          && current.current.snapshot.csrf === csrf) void verify(true)
    }).finally(() => { if (touch.current === controller) touch.current = null })
  }, [verify])

  return { state, verify, signIn, signOut, changePassword, saveProfile, profileSaving, reauthenticate, adminCommand, teamChange, linkChange, poolChange, endpointChange, modelConfigChange, activity }
}
