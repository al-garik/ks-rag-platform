// Actual Chromium via a local DevTools pipe. Inputs arrive only via stdin.
import { spawn } from 'node:child_process'
import { readFileSync } from 'node:fs'

const input = JSON.parse(readFileSync(0, 'utf8'))
const origin = 'http://127.0.0.1:5174'
const child = spawn('chromium', ['--headless', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
  '--password-store=basic', '--remote-debugging-pipe', `--user-data-dir=${input.profile}`, 'about:blank'],
{ stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] })
const waiters = new Map()
let last = Buffer.alloc(0)
let nextId = 0
let stage = 'launch'
child.stdio[4].on('data', (data) => {
  last = Buffer.concat([last, data])
  for (let split; (split = last.indexOf(0)) >= 0;) {
    const message = JSON.parse(last.subarray(0, split).toString())
    last = last.subarray(split + 1)
    const resolve = waiters.get(message.id)
    if (resolve) {
      waiters.delete(message.id)
      resolve(message)
    }
  }
})

async function call(method, params = {}, sessionId) {
  const id = ++nextId
  const answer = new Promise((resolve) => waiters.set(id, resolve))
  child.stdio[3].write(JSON.stringify({ id, method, params, sessionId }) + '\0')
  const timeout = setTimeout(() => waiters.get(id)?.({ error: {} }), 9000)
  const result = await answer
  clearTimeout(timeout)
  if (result.error) throw new Error('Chromium command failed')
  return result.result
}

try {
  const { targetId } = await call('Target.createTarget', { url: 'about:blank' })
  const { sessionId } = await call('Target.attachToTarget', { targetId, flatten: true })
  stage = 'navigate'
  await call('Page.navigate', { url: origin }, sessionId)
  async function evaluate(expression) {
    const r = await call('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }, sessionId)
    if (r.exceptionDetails) throw new Error('Browser expression failed')
    return r.result.value
  }
  for (let i = 0; i < 80; i++) {
    if (await evaluate(`location.origin === ${JSON.stringify(origin)} && document.readyState === 'complete'`)) break
    await new Promise((done) => setTimeout(done, 75))
  }
  stage = 'identity flow'
  const flow = await evaluate(`(async () => {
    const post = (route, payload, csrf) => fetch('/api/identity/' + route, { method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-KSRAG-Request': 'identity', ...(csrf && { 'X-KSRAG-CSRF': csrf }) },
      body: JSON.stringify(payload) });
    const account = () => fetch('/api/identity/account');
    const setup = await post('setup', ${JSON.stringify(input.setup)});
    const unauthed = await account();
    const form = await fetch('/api/identity/login', { method: 'POST', body: 'login=admin-01' });
    const login = await post('login', ${JSON.stringify(input.login)});
    const current = await account();
    const first = await current.json();
    const deny = await post('logout', {});
    const reauth = await post('reauthenticate', { password: ${JSON.stringify(input.login.password)} }, first.session.csrf);
    const second = await reauth.json();
    return { setup: setup.status, unauthed: unauthed.status, form: form.status, login: login.status,
      view: current.status, deny: deny.status, rotation: reauth.status, fresh: second.session.fresh,
      order: first.session.csrf !== second.session.csrf, hidden: !document.cookie.includes('ksrag-test-session'),
      headers: current.headers.get('Cache-Control') === 'no-store' && current.headers.get('Referrer-Policy') === 'no-referrer' };
  })()`)
  const goal = { setup: 204, unauthed: 401, form: 403, login: 200, view: 200, deny: 403, rotation: 200,
    fresh: true, order: true, hidden: true, headers: true }
  for (const key of Object.keys(goal)) if (flow[key] !== goal[key]) throw new Error('Unexpected browser outcome')
  stage = 'cookie flags'
  const { cookies } = await call('Network.getCookies', { urls: [origin] }, sessionId)
  const session = cookies.find((cookie) => cookie.name === 'ksrag-test-session')
  if (!session?.httpOnly || session.secure || session.path !== '/' || session.sameSite !== 'Lax' || !session.session) {
    throw new Error('Unexpected browser cookie properties')
  }
  stage = 'durable logout'
  const result = await evaluate(`(async () => {
    const account = await fetch('/api/identity/account');
    const { session: { csrf } } = await account.json();
    const logout = await fetch('/api/identity/logout', {method:'POST', headers:{ 'Content-Type':'application/json',
      'X-KSRAG-Request':'identity', 'X-KSRAG-CSRF':csrf }, body:'{}'});
    return logout.status === 204 && (await fetch('/api/identity/account')).status === 401;
  })()`)
  if (!result) throw new Error('Unexpected logout outcome')
  await call('Browser.close')
  console.log('Chromium: verified same-origin setup/login/account/rotation/logout on test preview')
} catch {
  console.error(`Chromium identity probe failed at ${stage}`)
  process.exitCode = 1
} finally {
  child.stdio[3].end()
  child.kill()
  child.stdio[4].destroy()
}
