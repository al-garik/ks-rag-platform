import { validProof } from './bootstrap'

// Browser endpoint bindings, not a second domain model. Nothing here persists authority.
export const avatarIcons = ['initials', 'person', 'star', 'book', 'leaf'] as const
export const avatarColors = ['blue', 'teal', 'violet', 'amber'] as const
export type Profile = {
  display_name: string; contact_email: string | null
  avatar_icon: typeof avatarIcons[number]; avatar_color: typeof avatarColors[number]
}
export type Role = 'admin' | 'user'
export type Account = { id: string; login: string; role: Role; profile: Profile }
export type Snapshot = { account: Account; csrf: string; fresh: boolean }
export type AdminCommand = 'make-admin' | 'make-user' | 'enable' | 'disable' | 'revoke-sessions'
export type AdminSearch = { search: string; role: Role | ''; state: 'active' | 'disabled' | ''; after: string }
export type AdminUser = Omit<Account, 'profile'> & { active: boolean; profile: Omit<Profile, 'contact_email'> }
export type AdminDetail = { user: AdminUser & { profile: Profile; version: string }; audit: AuditEvent[] }
type AuditEvent = { action: 'role-change' | 'account-disable' | 'account-enable' | 'sessions-revoke'; role: Role | null; actor: string; at: string }
type AdminPage = { users: AdminUser[]; next: string | null }
export type Credentials = { login: string; password: string }
export type ProofEntry = Credentials & { proof: string }
export type Setup = ProofEntry & { operation_id: string }
export type PasswordChange = { current_password: string; new_password: string }
export type Failure = 'unauthenticated' | 'credentials' | 'incorrect-current-password' | 'invalid' | 'invalid-profile-display_name' | 'invalid-profile-contact_email' | 'invalid-profile-avatar' | 'throttled' | 'unavailable' | 'freshness' | 'missing' | 'account-changed' | 'last-admin'

export class IdentityError extends Error {
  constructor(readonly kind: Failure, readonly retrySeconds?: number) {
    super(kind)
  }
}

const loginPattern = /^[A-Za-z0-9][A-Za-z0-9._-]{1,62}[A-Za-z0-9]$/
export const validLogin = (value: string) => loginPattern.test(value) && !/\s/.test(value)

function object(value: unknown): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) throw new IdentityError('unavailable')
  return value as Record<string, unknown>
}

function option<T extends string>(options: readonly T[], value: unknown): value is T {
  return options.some((item) => item === value)
}

function snapshot(data: unknown): Snapshot {
  const body = object(data)
  const { id, login, role, profile } = object(body.account)
  const { csrf, fresh } = object(body.session)
  const { display_name, contact_email, avatar_icon, avatar_color } = object(profile)
  if (typeof id !== 'string' || typeof login !== 'string' || !validLogin(login) || login !== login.toLowerCase()
      || (role !== 'admin' && role !== 'user') || typeof csrf !== 'string' || !validProof(csrf) || typeof fresh !== 'boolean'
      || typeof display_name !== 'string' || (contact_email !== null && typeof contact_email !== 'string')
      || !option(avatarIcons, avatar_icon) || !option(avatarColors, avatar_color)) {
    throw new IdentityError('unavailable')
  }
  return { account: { id, login, role, profile: { display_name, contact_email, avatar_icon, avatar_color } }, csrf, fresh }
}

const validId = (id: unknown): id is string => typeof id === 'string' && /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(id)
const userAction = (id: string) => {
  if (!validId(id)) throw new IdentityError('missing')
  return `admin/users/${id}` as const
}

function adminUser(data: unknown): AdminUser {
  const { id, login, role, active, profile } = object(data)
  const { display_name, avatar_color, avatar_icon } = object(profile)
  if (!validId(id) || typeof login !== 'string' || !validLogin(login) || login !== login.toLowerCase()
      || (role !== 'admin' && role !== 'user') || typeof active !== 'boolean'
      || typeof display_name !== 'string' || !option(avatarIcons, avatar_icon) || !option(avatarColors, avatar_color)) {
    throw new IdentityError('unavailable')
  }
  return { id, login, role, active, profile: { display_name, avatar_color, avatar_icon } }
}

function adminDetail(data: unknown): AdminDetail {
  const { user, audit } = object(data)
  const rawUser = object(user)
  const { version } = rawUser
  const { contact_email } = object(rawUser.profile)
  if (typeof version !== 'string' || !/^\d{1,19}$/.test(version) || (contact_email !== null && typeof contact_email !== 'string')
      || !Array.isArray(audit) || audit.length > 20) throw new IdentityError('unavailable')
  const parsed = adminUser(user)
  return { user: { ...parsed, version, profile: { ...parsed.profile, contact_email } }, audit: audit.map((value): AuditEvent => {
    const { action, actor, role, at } = object(value)
    if (!option(['role-change', 'account-disable', 'account-enable', 'sessions-revoke'], action)
        || (role !== 'admin' && role !== 'user' && role !== null) || (action === 'role-change') !== (role !== null)
        || typeof actor !== 'string' || !validLogin(actor) || typeof at !== 'string' || !Number.isFinite(Date.parse(at))) {
      throw new IdentityError('unavailable')
    }
    return { action, role, actor, at }
  }) }
}

async function request(action: 'account' | 'login' | 'setup' | 'logout' | 'activity' | 'register' | 'recover' | 'change-password' | 'profile' | 'reauthenticate' | 'admin/users' | `admin/users/${string}`,
                       body?: Credentials | Setup | ProofEntry | PasswordChange | Profile | AdminSearch | { command: AdminCommand; version: string } | { password: string } | Record<string, never>,
                       csrf?: string, signal?: AbortSignal): Promise<Response> {
  try {
    const timeout = AbortSignal.timeout(10_000)
    const response = await fetch('/api/identity/' + action, {
      method: body ? 'POST' : 'GET',
      headers: body ? {
        'Content-Type': 'application/json',
        'X-KSRAG-Request': 'identity',
        ...(csrf ? { 'X-KSRAG-CSRF': csrf } : {}),
      } : undefined,
      body: body && JSON.stringify(body),
      credentials: 'same-origin', cache: 'no-store', redirect: 'error', referrerPolicy: 'no-referrer',
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    })
    const expected = !body || action === 'login' || action === 'reauthenticate' || action === 'admin/users' ? 200 : 204
    if (response.status === expected) return response
    if (response.status === 401) throw new IdentityError(action === 'login' || action === 'reauthenticate' ? 'credentials' : 'unauthenticated')
    if (response.status === 429) {
      const retry = Number(response.headers.get('Retry-After'))
      throw new IdentityError('throttled', Number.isInteger(retry) && retry > 0 && retry <= 300 ? retry : 1)
    }
    if (response.status === 400 && action === 'change-password'
        && object(await response.json()).status === 'incorrect-current-password') {
      throw new IdentityError('incorrect-current-password')
    }
    if (response.status === 400 && action === 'profile') {
      const status = object(await response.json()).status
      if (status === 'invalid-profile-display_name' || status === 'invalid-profile-contact_email' || status === 'invalid-profile-avatar') {
        throw new IdentityError(status)
      }
    }
    if (action.startsWith('admin/users/')) {
      if (response.status === 404) throw new IdentityError('missing')
      if (response.status === 403 && object(await response.json()).status === 'fresh-password-required') throw new IdentityError('freshness')
      if (response.status === 409) {
        throw new IdentityError(object(await response.json()).status === 'last-administrator' ? 'last-admin' : 'account-changed')
      }
    }
    if (response.status === 400 || response.status === 403) throw new IdentityError('invalid')
    throw new IdentityError('unavailable')
  } catch (error) {
    // Never surface URLs, bodies, headers or browser exception details in the UI or console.
    if (error instanceof IdentityError) throw error
    throw new IdentityError('unavailable')
  }
}

async function account(signal: AbortSignal) {
  const response = await request('account', undefined, undefined, signal)
  try { return snapshot(await response.json()) } catch { throw new IdentityError('unavailable') }
}

export const identity = {
  account,
  async login(body: Credentials) { await request('login', body) },
  async setup(body: Setup) { await request('setup', body) },
  async redeem(action: 'register' | 'recover', body: ProofEntry) { await request(action, body) },
  async users(filters: AdminSearch, csrf: string, signal: AbortSignal): Promise<AdminPage> {
    const { users, next } = object(await (await request('admin/users', filters, csrf, signal)).json())
    if (!Array.isArray(users) || users.length > 20 || (next !== null && (typeof next !== 'string' || !validLogin(next)))) {
      throw new IdentityError('unavailable')
    }
    return { users: users.map(adminUser), next }
  },
  async user(id: string, signal: AbortSignal) {
    return adminDetail(await (await request(userAction(id), undefined, undefined, signal)).json())
  },
  async reauthenticate(password: string, csrf: string): Promise<string> {
    try {
      const rotated = object(object(await (await request('reauthenticate', { password }, csrf)).json()).session).csrf
      if (typeof rotated !== 'string' || !validProof(rotated) || rotated === csrf) throw new IdentityError('unavailable')
      return rotated
    } catch (error) { throw error instanceof IdentityError ? error : new IdentityError('unavailable') }
  },
  async adminCommand(id: string, command: AdminCommand, version: string, csrf: string) {
    await request(userAction(id), { command, version }, csrf)
  },
  async saveProfile(body: Profile, csrf: string) { await request('profile', body, csrf) },
  async changePassword(body: PasswordChange, csrf: string) { await request('change-password', body, csrf) },
  async logout(csrf: string) { await request('logout', {}, csrf) },
  async activity(csrf: string, signal: AbortSignal) { await request('activity', {}, csrf, signal) },
}

export function newOperationId() {
  // randomUUID is restricted to secure contexts; managed HTTP still has getRandomValues.
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  bytes[6] = (bytes[6] & 15) | 64
  bytes[8] = (bytes[8] & 63) | 128
  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join('-')
}
