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
export type AdminDetail = { user: AdminUser & { profile: Profile; version: string }; audit: AuditEvent[]; teams: Pick<Team, 'id' | 'name' | 'active'>[] }
type AuditEvent = { action: 'role-change' | 'account-disable' | 'account-enable' | 'sessions-revoke'; role: Role | null; actor: string; at: string }
type AdminPage = { users: AdminUser[]; next: string | null }
export type Team = { id: string; name: string; active: boolean; member_count: number; version: string }
export type TeamCursor = { name: string; id: string }
export type TeamPage = { teams: Team[]; next: TeamCursor | null }
export type Person = { id: string; login: string; active: boolean; display_name: string }
export type PeoplePage = { people: Person[]; next: string | null }
const teamAuditActions = ['team-create', 'team-rename', 'team-enable', 'team-disable', 'member-add', 'member-remove'] as const
export type TeamAudit = { id: string; action: typeof teamAuditActions[number]; actor: string; member: string | null; at: string }
export type TeamDetail = { team: Team; audit: TeamAudit[] }
export type TeamChange = { kind: 'create'; name: string } | { id: string; version: string } & (
  { kind: 'rename'; name: string } | { kind: 'disable' | 'enable' } | { kind: 'add' | 'remove'; member: string })
export type LinkKind = 'invitations' | 'recovery'
export const linkStates = ['pending', 'accepted', 'expired', 'revoked'] as const
export type LinkState = typeof linkStates[number]
export type LinkRecord = { id: string; state: LinkState; role: Role | null; team: string | null; team_id: string | null; login: string | null;
  issuer: string; issued_at: string; expires_at: string }
export type LinkPage = { links: LinkRecord[]; next: string | null }
export const linkEvents = ['invite-issue', 'invite-revoke', 'invite-redeem', 'recovery-issue', 'recovery-revoke', 'recovery-redeem'] as const
export type LinkEvent = { action: typeof linkEvents[number]; at: string; actor: string | null; target: string | null; outcome: 'committed';
  team: string | null; team_id: string | null; login: string | null; role: Role | null }
export type LinkReceipt = { id: string; proof: string; expires_at: string }
export type LinkChange = { kind: LinkKind; id: string } & ({ action: 'revoke' } | { action: 'issue'; fields: Record<string, string> })
type LinksPath = `admin/${LinkKind}/${'list' | 'history' | 'issue' | 'status' | 'revoke'}` | 'admin/recovery/targets'
export type PoolValues = { name: string; description: string; concurrency_cap: number; enabled: boolean }
export type Pool = PoolValues & { id: string; version: string; endpoint_count: number }
export type PoolCursor = Pick<Pool, 'name' | 'id'>
export type PoolChange = PoolValues & { pool?: Pick<Pool, 'id' | 'version'> }
const poolsPath = 'admin/model-services/pools'
type PoolsPath = typeof poolsPath | `${typeof poolsPath}/${string}`
const endpointsPath = 'admin/model-services/endpoints'
type EndpointsPath = typeof endpointsPath | `${typeof endpointsPath}/${string}`
export const authModes = ['none', 'bearer', 'anthropic_key'] as const
export type AuthMode = typeof authModes[number]
export type EndpointValues = { name: string; base_url: string; trust: 'local' | 'external'; auth: AuthMode;
  concurrency_cap: number; queue_ms: number; transport_ms: number; rate_per_minute: number | null; retries: number }
export type Endpoint = EndpointValues & { id: string; version: string;
  pool: Pick<Pool, 'id' | 'name' | 'enabled'> | null; credential_configured: boolean }
export type EndpointChange = EndpointValues & { endpoint?: Pick<Endpoint, 'id' | 'version'>;
  pool_id: string; credential_action: 'unchanged' | 'replace' | 'remove'; secret: string }
const modelConfigPath = 'admin/model-services/config'
type ModelConfigPath = `${typeof modelConfigPath}/${string}`
const configConflicts = ['model-config-changed', 'binding-reference-unavailable', 'binding-incompatible',
  'binding-pool-unavailable'] as const
export const modelOperations = ['chat', 'dense_embedding', 'learned_sparse_embedding', 'rerank'] as const
export type ModelOperation = typeof modelOperations[number]
export type ModelAdapter = { id: string; version: number; operation: ModelOperation; path: string; auth_modes: AuthMode[]; features: string[] }
type RegistryVersion = { id: string; version: string }
export type RegisteredModelValues = { name: string; provider_model_id: string; model_revision: string | null }
export type RegisteredModel = RegistryVersion & RegisteredModelValues & { has_embeddings: boolean; operations: ModelOperation[] }
export type BindingSettings = Record<string, string | number | boolean | null | Record<string, string | number | null>>
export type BindingValues = { operation: ModelOperation; adapter_id: string; adapter_version: number; path: string; settings: BindingSettings;
  endpoint_id: string; pool_id: string }
export type Binding = RegistryVersion & Omit<BindingValues, 'endpoint_id' | 'pool_id'> & {
  endpoint: Pick<Endpoint, 'id' | 'version' | 'name' | 'base_url' | 'auth' | 'concurrency_cap' | 'pool'>; pool: Endpoint['pool'];
  state: 'configured' | 'reference-unavailable' | 'incompatible' | 'capacity-review' | 'embedding-version-unknown' | 'embedding-settings-incomplete' }
export type ModelConfigChange = { kind: 'register'; values: RegisteredModelValues & BindingValues }
  | { kind: 'models'; values: RegisteredModelValues; editing: RegistryVersion }
  | { kind: 'bindings'; values: BindingValues; model: RegistryVersion; editing?: RegistryVersion }
const verificationPath = 'admin/model-services/verification'
type VerificationPath = `${typeof verificationPath}/${'read' | 'prepare' | 'test' | 'reconcile' | 'activate' | 'development-plan'}`
export type VerificationSelection = { endpoint_id: string; endpoint_version: string } & (
  { binding_id: string; binding_version: string; model_id: string; model_version: string; operation: ModelOperation }
  | { binding_id?: never; operation?: never })
const verificationProbes = ['basic', 'model-list', 'discover', 'vision', 'tool-call', 'tool-result', 'tei-info', 'embedding-shape'] as const
const verificationStates = ['prepared', 'pending', 'settled', 'unresolved'] as const
const verificationCommands = ['prepared', 'recorded', 'replay', 'conflict', 'changed', 'in-progress', 'ineligible', 'proof-unavailable'] as const
export type VerificationProbe = Exclude<typeof verificationProbes[number], 'basic' | 'model-list'>
export type VerificationResult = { id: string; at: string; state: typeof verificationStates[number]; code: string | null; current: boolean; recovery: boolean; probe: typeof verificationProbes[number]; revisions: { endpoint: string; model: string | null; binding: string | null } }
export type PreviewCheck = { id: string; selection: VerificationSelection; probe: VerificationProbe | null; target: string; used: boolean; own: boolean }
export type TeiInspection = { id: string; model_id: string; model_revision: string | null; operation: Exclude<ModelOperation, 'chat'> | null; max_input_length: number | null }
export type VerificationStatus = { ready: boolean; reason: string | null; retries_ignored: boolean; results: VerificationResult[]; catalog: { id: string; ids: string[]; truncated: boolean } | null; tei_reason: string | null; inspection: TeiInspection | null; shape_reason: string | null; shape: { id: string; dimension: number | null; sparse_entries: number | null } | null }
export type EndpointBinding = Binding & { model: Pick<RegisteredModel, 'id' | 'version' | 'name' | 'provider_model_id' | 'model_revision'> }
type ConfigRecords = { models: RegisteredModel; bindings: Binding; 'endpoint-bindings': EndpointBinding }
export type ConfigPage<T> = { items: T[]; next: string | null }
type TeamsPath = 'admin/teams' | `admin/teams/${string}`
export type Credentials = { login: string; password: string }
export type ProofEntry = Credentials & { proof: string }
export type Setup = ProofEntry & { operation_id: string }
export type PasswordChange = { current_password: string; new_password: string }
export type Failure = 'unauthenticated' | 'credentials' | 'incorrect-current-password' | 'invalid' | 'invalid-profile-display_name' | 'invalid-profile-contact_email' | 'invalid-profile-avatar' | 'throttled' | 'unavailable' | 'freshness' | 'missing' | 'account-changed' | 'last-admin' | 'team-changed' | 'member-ineligible' | 'already-issued' | 'pool-changed' | 'endpoint-changed' | 'endpoint-pool-unavailable' | 'endpoint-credential-conflict' | 'endpoint-custody-unavailable' | typeof configConflicts[number] | 'denied'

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
  const { user, audit, teams } = object(data)
  const rawUser = object(user)
  const { version } = rawUser
  const { contact_email } = object(rawUser.profile)
  if (typeof version !== 'string' || !/^\d{1,19}$/.test(version) || (contact_email !== null && typeof contact_email !== 'string')
      || !Array.isArray(audit) || audit.length > 20 || !Array.isArray(teams)) throw new IdentityError('unavailable')
  const parsed = adminUser(user)
  const memberships = teams.map((value) => {
    const { id, name, active } = object(value)
    if (!validId(id) || typeof name !== 'string' || typeof active !== 'boolean') throw new IdentityError('unavailable')
    return { id, name, active }
  })
  return { user: { ...parsed, version, profile: { ...parsed.profile, contact_email } }, teams: memberships, audit: audit.map((value): AuditEvent => {
    const { action, actor, role, at } = object(value)
    if (!option(['role-change', 'account-disable', 'account-enable', 'sessions-revoke'], action)
        || (role !== 'admin' && role !== 'user' && role !== null) || (action === 'role-change') !== (role !== null)
        || typeof actor !== 'string' || !validLogin(actor) || typeof at !== 'string' || !Number.isFinite(Date.parse(at))) {
      throw new IdentityError('unavailable')
    }
    return { action, role, actor, at }
  }) }
}

const versionString = (value: unknown): value is string => typeof value === 'string' && /^(0|[1-9]\d{0,18})$/.test(value)
const loginKey = (value: unknown): value is string => typeof value === 'string' && validLogin(value) && value === value.toLowerCase()
const teamPath = (id: string) => {
  if (!validId(id)) throw new IdentityError('missing')
  return `admin/teams/${id}` as const
}
function teamRecord(data: unknown): Team {
  const { id, name, active, member_count, version } = object(data)
  if (!validId(id) || typeof name !== 'string' || typeof active !== 'boolean'
    || typeof member_count !== 'number' || !Number.isSafeInteger(member_count) || member_count < 0 || !versionString(version)) {
    throw new IdentityError('unavailable')
  }
  return { id, name, active, member_count, version }
}
function teamAudit(data: unknown): TeamAudit {
  const { id, action, actor, member, at } = object(data)
  if (!versionString(id) || !option(teamAuditActions, action) || !loginKey(actor) || (member !== null && !loginKey(member))
    || action.startsWith('member-') !== (member !== null) || typeof at !== 'string' || !Number.isFinite(Date.parse(at))) {
    throw new IdentityError('unavailable')
  }
  return { id, action, actor, member, at }
}
function personRecord(data: unknown): Person {
  const { id, login, active, display_name } = object(data)
  if (!validId(id) || !loginKey(login) || typeof active !== 'boolean' || typeof display_name !== 'string') {
    throw new IdentityError('unavailable')
  }
  return { id, login, active, display_name }
}

const nullableText = (value: unknown): value is string | null => value === null || typeof value === 'string'
const nullableRole = (value: unknown): value is Role | null => value === null || value === 'admin' || value === 'user'
const dateString = (value: unknown): value is string => typeof value === 'string' && Number.isFinite(Date.parse(value))

function linkRecord(value: unknown): LinkRecord {
  const { id, state, role, team, team_id, login, issuer, issued_at, expires_at } = object(value)
  if (!validId(id) || !option(linkStates, state) || !nullableRole(role) || !nullableText(team) || (team_id !== null && !validId(team_id)) || !nullableText(login)
      || !loginKey(issuer) || !dateString(issued_at) || !dateString(expires_at)) throw new IdentityError('unavailable')
  return { id, state, role, team, team_id, login, issuer, issued_at, expires_at }
}

function linkEvent(value: unknown): LinkEvent {
  const { action, at, actor, target, outcome, team, team_id, login, role } = object(value)
  if (!option(linkEvents, action) || !dateString(at) || !nullableText(actor) || !nullableText(target) || outcome !== 'committed'
      || !nullableText(team) || (team_id !== null && !validId(team_id)) || !nullableText(login) || !nullableRole(role)) throw new IdentityError('unavailable')
  return { action, at, actor, target, outcome, team, team_id, login, role }
}

async function request(action: 'account' | 'login' | 'setup' | 'logout' | 'activity' | 'register' | 'recover' | 'change-password' | 'profile' | 'reauthenticate' | 'admin/users' | `admin/users/${string}` | TeamsPath | LinksPath | PoolsPath | EndpointsPath | ModelConfigPath | VerificationPath,
                       body?: Credentials | Setup | ProofEntry | PasswordChange | Profile | AdminSearch | { command: AdminCommand; version: string } | { password: string } | Record<string, string> | (PoolValues & { version?: string }) | (EndpointChange & { version?: string }) | Record<string, unknown>,
                       csrf?: string, signal?: AbortSignal, configStatus?: 200 | 201 | 204): Promise<Response> {
  try {
    const timeout = AbortSignal.timeout(action === `${verificationPath}/test` ? 125_000 : 10_000)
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
    const links = /^admin\/(invitations|recovery)\//.test(action)
    const issue = links && action.endsWith('/issue')
    const expected = ((action === poolsPath || action === endpointsPath) && body) || action === 'admin/teams' || issue ? 201 : !body || action === 'login' || action === 'reauthenticate' || action === 'admin/users'
      || action === `${poolsPath}/list` || action === `${endpointsPath}/list` || links && !action.endsWith('/revoke') || (action.startsWith('admin/teams/') && !action.includes('/commands/')) ? 200 : 204
    if (response.status === (configStatus ?? expected)) return response
    if (response.status === 401) throw new IdentityError(action === 'login' || action === 'reauthenticate' ? 'credentials' : 'unauthenticated')
    if (response.status === 429) {
      // Creation may have committed before its separate receipt handoff was throttled.
      if (configStatus === 201 || action === 'admin/teams' || action === endpointsPath || issue || (action.startsWith(poolsPath) && action !== `${poolsPath}/list`)) throw new IdentityError('unavailable')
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
    if (links) {
      if (response.status === 403 && object(await response.json()).status === 'fresh-password-required') throw new IdentityError('freshness')
      if (issue && response.status === 409 && object(await response.json()).status === 'already-issued') throw new IdentityError('already-issued')
    }
    if (action === `${verificationPath}/reconcile` && response.status === 403) {
      throw new IdentityError(object(await response.json()).status === 'fresh-password-required' ? 'freshness' : 'denied')
    }
    if (configStatus) {
      if (response.status === 403) throw new IdentityError('denied')
      if (response.status === 404) throw new IdentityError('missing')
      if (response.status === 409) {
        const { status } = object(await response.json())
        if (option(configConflicts, status)) throw new IdentityError(status)
      }
    }
    if (action.startsWith(endpointsPath)) {
      if (response.status === 403) throw new IdentityError(object(await response.json()).status === 'fresh-password-required' ? 'freshness' : 'denied')
      if (response.status === 404) throw new IdentityError('missing')
      if (response.status === 409 || response.status === 503) {
        const { status } = object(await response.json())
        if (status === 'endpoint-changed' || status === 'endpoint-pool-unavailable' || status === 'endpoint-credential-conflict'
            || status === 'endpoint-custody-unavailable') throw new IdentityError(status)
      }
    }
    if (action.startsWith(poolsPath)) {
      if (response.status === 403) throw new IdentityError(object(await response.json()).status === 'fresh-password-required' ? 'freshness' : 'denied')
      if (response.status === 404) throw new IdentityError('missing')
      if (response.status === 409) throw new IdentityError('pool-changed')
    }
    if (action.startsWith('admin/teams')) {
      if (response.status === 404) throw new IdentityError('missing')
      if (response.status === 403 && object(await response.json()).status === 'fresh-password-required') throw new IdentityError('freshness')
      if (response.status === 409) {
        throw new IdentityError(object(await response.json()).status === 'member-ineligible' ? 'member-ineligible' : 'team-changed')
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
  async teams(search: string, cursor: TeamCursor | null, csrf: string, signal: AbortSignal): Promise<TeamPage> {
    const { teams, next } = object(await (await request('admin/teams/search', {
      search, after_name: cursor?.name ?? '', after_id: cursor?.id ?? '',
    }, csrf, signal)).json())
    if (!Array.isArray(teams) || teams.length > 20) throw new IdentityError('unavailable')
    const records = teams.map(teamRecord)
    if (next === null) return { teams: records, next }
    const { id, name } = object(next)
    if (!validId(id) || typeof name !== 'string' || records.at(-1)?.id !== id || records.at(-1)?.name !== name) {
      throw new IdentityError('unavailable')
    }
    return { teams: records, next: { id, name } }
  },
  async team(id: string, signal: AbortSignal): Promise<TeamDetail> {
    const { team, audit } = object(await (await request(teamPath(id), undefined, undefined, signal)).json())
    const record = teamRecord(team)
    if (record.id !== id || !Array.isArray(audit) || audit.length > 20) throw new IdentityError('unavailable')
    return { team: record, audit: audit.map(teamAudit) }
  },
  async teamPeople(id: string, kind: 'members' | 'candidates', search: string, after: string | null,
                   csrf: string, signal: AbortSignal): Promise<PeoplePage> {
    const { people, next } = object(await (await request(`${teamPath(id)}/${kind}`, { search, after: after ?? '' }, csrf, signal)).json())
    if (!Array.isArray(people) || people.length > 20 || (next !== null && !loginKey(next))) throw new IdentityError('unavailable')
    return { people: people.map(personRecord), next }
  },
  async links(kind: LinkKind, state: LinkState | '', after: string, csrf: string, signal: AbortSignal): Promise<LinkPage> {
    const { links, next } = object(await (await request(`admin/${kind}/list`, { state, after }, csrf, signal)).json())
    if (!Array.isArray(links) || links.length > 20 || (next !== null && (!validId(next) || object(links.at(-1)).id !== next))) {
      throw new IdentityError('unavailable')
    }
    return { links: links.map(linkRecord), next }
  },
  async recoveryTargets(search: string, after: string, csrf: string, signal: AbortSignal) {
    const { targets, next } = object(await (await request('admin/recovery/targets', { search, after }, csrf, signal)).json())
    if (!Array.isArray(targets) || targets.length > 20 || (next !== null && !loginKey(next))) throw new IdentityError('unavailable')
    return { targets: targets.map((value) => {
      const { id, login, display_name } = object(value)
      if (!validId(id) || !loginKey(login) || typeof display_name !== 'string') throw new IdentityError('unavailable')
      return { id, login, display_name }
    }), next }
  },
  async linkStatus(kind: LinkKind, id: string, csrf: string, signal: AbortSignal) {
    const { link } = object(await (await request(`admin/${kind}/status`, { id }, csrf, signal)).json())
    if (link === null) return null
    const result = linkRecord(link)
    if (result.id !== id) throw new IdentityError('unavailable')
    return result
  },
  async linkHistory(kind: LinkKind, id: string, csrf: string, signal: AbortSignal): Promise<LinkEvent[]> {
    const { events } = object(await (await request(`admin/${kind}/history`, { id }, csrf, signal)).json())
    if (!Array.isArray(events) || events.length > 20) throw new IdentityError('unavailable')
    return events.map(linkEvent)
  },
  async linkChange(change: LinkChange, csrf: string): Promise<LinkReceipt | undefined> {
    const response = await request(`admin/${change.kind}/${change.action}`,
      { ...(change.action === 'issue' ? change.fields : {}), id: change.id }, csrf)
    if (change.action === 'revoke') return
    const { id, expires_at, proof } = object(await response.json())
    if (!validId(id) || id !== change.id || !dateString(expires_at) || typeof proof !== 'string' || !validProof(proof)) {
      throw new IdentityError('unavailable')
    }
    return { id, expires_at, proof }
  },
  async verification(selection: VerificationSelection, csrf: string, signal: AbortSignal): Promise<VerificationStatus> {
    const { ready, reason, retries_ignored, results, catalog, tei_reason, inspection, shape_reason, shape } = object(await (await request(`${verificationPath}/read`, selection, csrf, signal, 200)).json())
    if (typeof ready !== 'boolean' || !nullableText(reason) || !nullableText(tei_reason) || !nullableText(shape_reason) || typeof retries_ignored !== 'boolean' || !Array.isArray(results) || results.length > 12) {
      throw new IdentityError('unavailable')
    }
    const receipts = results.map((value) => {
      const { id, at, state, code, current, recovery, probe } = object(value)
      if (!validId(id) || !dateString(at) || !option(verificationStates, state) || !option(verificationProbes, probe) || !nullableText(code) || typeof current !== 'boolean' || typeof recovery !== 'boolean') {
        throw new IdentityError('unavailable')
      }
      const { endpoint, model, binding } = object(object(value).revisions)
      if (!versionString(endpoint) || (model !== null && !versionString(model)) || (binding !== null && !versionString(binding))) {
        throw new IdentityError('unavailable')
      }
      return { id, at, state, code, current, recovery, probe, revisions: { endpoint, model, binding } }
    })
    let suggestions: VerificationStatus['catalog'] = null
    if (catalog !== null) {
      const { id, ids, truncated } = object(catalog)
      if (!validId(id) || !receipts.some((receipt) => receipt.id === id && receipt.current && receipt.probe === 'discover'
            && receipt.state === 'settled' && receipt.code === 'verified') || typeof truncated !== 'boolean'
          || !Array.isArray(ids) || ids.length > 64 || new Set(ids).size !== ids.length
          || !ids.every((model) => typeof model === 'string' && model.length > 0 && Array.from(model).length <= 256)) {
        throw new IdentityError('unavailable')
      }
      suggestions = { id, ids, truncated }
    }
    let inspected: VerificationStatus['inspection'] = null
    if (inspection !== null) {
      const { id, model_id, model_revision, operation, max_input_length } = object(inspection)
      const exact = (value: unknown) => typeof value === 'string' && value.trim() === value && value.length > 0 && Array.from(value).length <= 256
      if (!validId(id) || !receipts.some((receipt) => receipt.id === id && receipt.current && receipt.probe === 'tei-info' && receipt.state === 'settled' && receipt.code === 'verified')
          || typeof model_id !== 'string' || !exact(model_id) || !nullableText(model_revision) || model_revision !== null && !exact(model_revision)
          || operation !== null && (!option(modelOperations, operation) || operation === 'chat')
          || max_input_length !== null && (typeof max_input_length !== 'number' || !Number.isInteger(max_input_length) || max_input_length < 1 || max_input_length >= 2 ** 31)) {
        throw new IdentityError('unavailable')
      }
      inspected = { id, model_id, model_revision, operation, max_input_length }
    }
    let observed: VerificationStatus['shape'] = null
    if (shape !== null) {
      const { id, dimension, sparse_entries } = object(shape)
      const count = (value: unknown, min: number): value is number => typeof value === 'number' && Number.isInteger(value) && value >= min && value <= 8192
      if (!validId(id) || !receipts.some((receipt) => receipt.id === id && receipt.current && receipt.probe === 'embedding-shape' && receipt.state === 'settled' && receipt.code === 'verified')) throw new IdentityError('unavailable')
      if (selection.operation === 'dense_embedding' && count(dimension, 1) && sparse_entries === null) observed = { id, dimension, sparse_entries }
      else if (selection.operation === 'learned_sparse_embedding' && dimension === null && count(sparse_entries, 0)) observed = { id, dimension, sparse_entries }
      else throw new IdentityError('unavailable')
    }
    return { ready, reason, retries_ignored, results: receipts, catalog: suggestions, tei_reason, inspection: inspected, shape_reason, shape: observed }
  },
  async previewVerificationPlan(csrf: string, signal: AbortSignal): Promise<PreviewCheck[]> {
    const { steps } = object(await (await request(`${verificationPath}/development-plan`, {}, csrf, signal, 200)).json())
    if (!Array.isArray(steps) || steps.length > 12 || !steps.every(({ id, selection, probe, target, used, own }) =>
      validId(id) && typeof target === 'string' && target.length <= 257 && typeof used === 'boolean' && typeof own === 'boolean' &&
      (probe === null || option(verificationProbes, probe) && probe !== 'basic' && probe !== 'model-list') &&
      validId(selection?.endpoint_id) && versionString(selection.endpoint_version) &&
      (selection.binding_id === undefined || validId(selection.binding_id) && versionString(selection.binding_version)
        && validId(selection.model_id) && versionString(selection.model_version) && option(modelOperations, selection.operation)))) {
      throw new IdentityError('unavailable')
    }
    return steps
  },
  async activateBinding(selection: VerificationSelection, csrf: string, signal: AbortSignal) {
    const { command } = object(await (await request(`${verificationPath}/activate`, selection, csrf, signal, 200)).json())
    if (!option(verificationCommands, command)) throw new IdentityError('unavailable')
    return command
  },
  async verificationCommand(phase: 'prepare' | 'test' | 'reconcile', selection: VerificationSelection, id: string, csrf: string,
                            signal: AbortSignal, previous?: string, probe?: VerificationProbe) {
    const { command } = object(await (await request(`${verificationPath}/${phase}`,
      { ...selection, action_id: id, ...(probe ? { probe } : {}), ...(phase === 'prepare' ? { previous: previous ?? '' } : {}) }, csrf, signal, 200)).json())
    if (!option(verificationCommands, command)) throw new IdentityError('unavailable')
    return command
  },
  async modelConfig<K extends keyof ConfigRecords>(kind: K, after: string, csrf: string, signal: AbortSignal, scope?: string, modelFilter?: string): Promise<ConfigPage<ConfigRecords[K]>> {
    if (scope && !validId(scope) || kind !== 'models' && !scope || modelFilter && (kind !== 'endpoint-bindings' || !validId(modelFilter))) throw new IdentityError('missing')
    const path = kind === 'bindings' ? `models/${scope}/bindings` : kind === 'endpoint-bindings' ? `endpoints/${scope}/bindings` : kind
    const result = object(await (await request(`${modelConfigPath}/${path}/list`,
      { after_id: after, ...(kind === 'models' && scope ? { scope } : {}), ...(modelFilter ? { model_id: modelFilter } : {}) }, csrf, signal, 200)).json())
    if (!Array.isArray(result.items) || result.items.length > 20 || result.next !== null && !validId(result.next)
      || !result.items.every((item) => { const { id, version } = object(item); return validId(id) && typeof version === 'string' && /^[1-9]\d{0,18}$/.test(version) })) {
      throw new IdentityError('unavailable')
    }
    if (kind === 'models' && !result.items.every((item) => {
      const { operations } = object(item)
      return Array.isArray(operations) && operations.length <= modelOperations.length
        && operations.every((value) => option(modelOperations, value)) && new Set(operations).size === operations.length
    })) throw new IdentityError('unavailable')
    if (kind === 'endpoint-bindings' && !result.items.every((item) => {
      const model = object(item.model)
      return validId(model.id) && versionString(model.version) && typeof model.name === 'string'
        && typeof model.provider_model_id === 'string' && nullableText(model.model_revision) && object(item.endpoint).id === scope
        && (!modelFilter || model.id === modelFilter)
        && option(modelOperations, item.operation)
    })) throw new IdentityError('unavailable')
    return { items: result.items, next: result.next }
  },
  async modelAdapters(csrf: string, signal: AbortSignal): Promise<ModelAdapter[]> {
    const { adapters } = object(await (await request(`${modelConfigPath}/adapters/list`, { after_id: '' }, csrf, signal, 200)).json())
    if (!Array.isArray(adapters)) throw new IdentityError('unavailable')
    return adapters
  },
  async modelConfigChange(change: ModelConfigChange, csrf: string) {
    const { kind, values } = change
    const editing = kind === 'register' ? undefined : change.editing
    if (editing && !validId(editing.id) || kind === 'bindings' && !validId(change.model.id)) throw new IdentityError('missing')
    const path = kind === 'bindings' ? `models/${change.model.id}/bindings` : kind
    const response = await request(`${modelConfigPath}/${path}${editing ? '/' + editing.id : ''}`,
      { ...values, ...(editing ? { version: editing.version } : {}), ...(kind === 'bindings' ? { model_version: change.model.version } : {}) },
      csrf, undefined, editing ? 204 : 201)
    if (editing) return editing.id
    const { id } = object(await response.json())
    if (!validId(id)) throw new IdentityError('unavailable')
    return id
  },
  async endpoints(after: string, csrf: string, signal: AbortSignal, scope?: { pool_id: string } | { endpoint_id: string }):
      Promise<{ endpoints: Endpoint[]; credentialStorageAvailable: boolean; next: string | null }> {
    const { endpoints, credential_storage_available, next } = object(await (await request(`${endpointsPath}/list`, { after_id: after, ...scope }, csrf, signal)).json())
    if (!Array.isArray(endpoints) || endpoints.length > 20 || typeof credential_storage_available !== 'boolean' ||
        (next !== null && !validId(next))) throw new IdentityError('unavailable')
    const records = endpoints.map((value): Endpoint => {
      const { id, version, name, base_url, trust, auth, pool, credential_configured, concurrency_cap,
        queue_ms, transport_ms, rate_per_minute, retries } = object(value)
      if (!validId(id) || !versionString(version) || typeof name !== 'string' || typeof base_url !== 'string' ||
          trust !== 'local' && trust !== 'external' || !option(authModes, auth) ||
          typeof credential_configured !== 'boolean' || typeof concurrency_cap !== 'number' || typeof queue_ms !== 'number' ||
          typeof transport_ms !== 'number' || rate_per_minute !== null && typeof rate_per_minute !== 'number' || typeof retries !== 'number') {
        throw new IdentityError('unavailable')
      }
      const selected = pool === null ? null : object(pool)
      if (selected !== null && (!validId(selected.id) || typeof selected.name !== 'string' || typeof selected.enabled !== 'boolean')) {
        throw new IdentityError('unavailable')
      }
      return { id, version, name, base_url, trust, auth,
        pool: selected && { id: selected.id as string, name: selected.name as string, enabled: selected.enabled as boolean },
        credential_configured, concurrency_cap, queue_ms, transport_ms, rate_per_minute, retries }
    })
    if (next !== null && records.at(-1)?.id !== next) throw new IdentityError('unavailable')
    return { endpoints: records, credentialStorageAvailable: credential_storage_available, next }
  },
  async endpointChange({ endpoint, ...values }: EndpointChange, csrf: string) {
    if (endpoint) {
      if (!validId(endpoint.id)) throw new IdentityError('missing')
      await request(`${endpointsPath}/${endpoint.id}`, { ...values, version: endpoint.version }, csrf)
      return endpoint.id
    }
    const { id } = object(await (await request(endpointsPath, values, csrf)).json())
    if (!validId(id)) throw new IdentityError('unavailable')
    return id
  },
  async pools(after: PoolCursor | undefined, csrf: string, signal: AbortSignal): Promise<{ pools: Pool[]; next: PoolCursor | null }> {
    const { pools, next } = object(await (await request(`${poolsPath}/list`, {
      after_name: after?.name ?? '', after_id: after?.id ?? '',
    }, csrf, signal)).json())
    if (!Array.isArray(pools) || pools.length > 20) throw new IdentityError('unavailable')
    const records = pools.map((value): Pool => {
      const { id, version, name, description, concurrency_cap, enabled, endpoint_count } = object(value)
      if (!validId(id) || !versionString(version) || typeof name !== 'string' || typeof description !== 'string'
        || typeof concurrency_cap !== 'number' || !Number.isInteger(concurrency_cap) || concurrency_cap < 1
        || concurrency_cap > 2147483647 || typeof enabled !== 'boolean' || typeof endpoint_count !== 'number' || !Number.isSafeInteger(endpoint_count) || endpoint_count < 0) throw new IdentityError('unavailable')
      return { id, version, name, description, concurrency_cap, enabled, endpoint_count }
    })
    if (next === null) return { pools: records, next }
    const { id, name } = object(next)
    if (!validId(id) || typeof name !== 'string' || records.at(-1)?.id !== id || records.at(-1)?.name !== name) throw new IdentityError('unavailable')
    return { pools: records, next: { id, name } }
  },
  async poolChange({ pool, ...values }: PoolChange, csrf: string) {
    if (pool) {
      if (!validId(pool.id)) throw new IdentityError('missing')
      await request(`${poolsPath}/${pool.id}`, { ...values, version: pool.version }, csrf)
    } else await request(poolsPath, values, csrf)
  },
  async teamChange(change: TeamChange, csrf: string): Promise<string> {
    if (change.kind === 'create') {
      const { id } = object(await (await request('admin/teams', { name: change.name }, csrf)).json())
      if (!validId(id)) throw new IdentityError('unavailable')
      return id
    }
    const body: Record<string, string> = { version: change.version }
    if ('name' in change) body.name = change.name
    if ('member' in change) body.member = change.member
    await request(`${teamPath(change.id)}/commands/${change.kind}`, body, csrf)
    return change.id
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
