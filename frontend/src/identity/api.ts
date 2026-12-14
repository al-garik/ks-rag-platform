import { validProof } from './bootstrap'

// Browser endpoint bindings, not a second domain model. Nothing here persists authority.
export type Account = { login: string; role: 'admin' | 'user' }
export type Snapshot = { account: Account; csrf: string }
export type Credentials = { login: string; password: string }
export type ProofEntry = Credentials & { proof: string }
export type Setup = ProofEntry & { operation_id: string }
export type PasswordChange = { current_password: string; new_password: string }
export type Failure = 'unauthenticated' | 'credentials' | 'incorrect-current-password' | 'invalid' | 'throttled' | 'unavailable'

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

function snapshot(data: unknown): Snapshot {
  const body = object(data)
  const { login, role } = object(body.account)
  const { csrf } = object(body.session)
  if (typeof login !== 'string' || !validLogin(login) || login !== login.toLowerCase()
      || (role !== 'admin' && role !== 'user') || typeof csrf !== 'string' || !validProof(csrf)) {
    throw new IdentityError('unavailable')
  }
  return { account: { login, role }, csrf }
}

async function request(action: 'account' | 'login' | 'setup' | 'logout' | 'activity' | 'register' | 'recover' | 'change-password',
                       body?: Credentials | Setup | ProofEntry | PasswordChange | Record<string, never>,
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
    const expected = action === 'account' || action === 'login' ? 200 : 204
    if (response.status === expected) return response
    if (response.status === 401) throw new IdentityError(action === 'login' ? 'credentials' : 'unauthenticated')
    if (response.status === 429) {
      const retry = Number(response.headers.get('Retry-After'))
      throw new IdentityError('throttled', Number.isInteger(retry) && retry > 0 && retry <= 300 ? retry : 1)
    }
    if (response.status === 400 && action === 'change-password'
        && object(await response.json()).status === 'incorrect-current-password') {
      throw new IdentityError('incorrect-current-password')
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
