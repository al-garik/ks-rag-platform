import { verifyCandidateWorkflow } from './model-verification.mjs'
import { verifyModels } from './model-bindings.mjs'
import { verifyR2Exemplars } from './r2-exemplars.mjs'
import { verifyEndpoints } from './model-endpoints.mjs'
import { verifyPools } from './model-pools.mjs'
import { verifyAdminLinks } from './admin-links.mjs'
import { choose, skipToEntry } from './controls.mjs'
import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { createInterface } from 'node:readline'
import { chromium } from 'playwright-core'
import axe from 'axe-core'
import { verifyProfile } from './profile.mjs'
import { verifyAccountEntry } from './account-entry.mjs'
import { assertInfrastructure } from './environment.smoke.test.mjs'

const origin = 'http://127.0.0.1:5174'
const protocol = createInterface({ input: process.stdin })
const messages = protocol[Symbol.asyncIterator]()
const input = JSON.parse((await messages.next()).value)
const user = 'Review-Operator-01'
const username = user.toLowerCase()
const visual = '.runtime/s022-visual'
const viewports = [[1440, 900], [1920, 1080], [2560, 1440], [3440, 1440], [1280, 800], [1024, 768], [768, 1024], [390, 844]]
let stage = 'infrastructure'
let context, page

async function checkLayout(page) {
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
}

async function checkA11y(page) {
  await page.evaluate(axe.source)
  const violations = await page.evaluate(async () => (await window.axe.run({
    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] },
  })).violations.map(({ id, nodes }) => ({ id, targets: nodes.map(({ target }) => target.filter((selector) => typeof selector === 'string' && /^[a-z0-9 >_:().#-]+$/i.test(selector))) })))
  if (violations.length) { console.error('Axe static selectors:', JSON.stringify(violations)); throw new Error('Accessibility rules: ' + violations.map(({ id }) => id).join(', ')) }
}

try {
  await assertInfrastructure(origin)
  console.error('PASS fixed frontend, HTML policy, proxy liveness and PostgreSQL readiness')
  stage = 'Chromium launch'
  const extension = fileURLToPath(new URL('./zoom', import.meta.url))
  context = await chromium.launchPersistentContext('', {
    executablePath: input.chromium, args: [`--disable-extensions-except=${extension}`, `--load-extension=${extension}`],
    locale: 'en-US', colorScheme: 'light', viewport: { width: 1440, height: 900 },
  })
  context.setDefaultTimeout(7500)
  page = context.pages()[0]
  const posts = []
  const leaks = []
  let errors = 0
  context.on('request', (req) => {
    if (req.method() === 'POST' && req.url().startsWith(`${origin}/api/identity/`)) posts.push(new URL(req.url()).pathname)
    if (req.url().includes(input.proof) || (req.headers().referer ?? '').includes(input.proof)) leaks.push('request')
  })
  if (input.credential) {
    context.on('request', (req) => {
      const includesCredential = (value) => value.includes(input.credential)
      if (includesCredential(req.url()) || Object.values(req.headers()).some(includesCredential)) leaks.push('credential URL/header')
      if (includesCredential(req.postData() ?? '') && !(req.method() === 'POST' &&
          req.url().startsWith(`${origin}/api/identity/admin/model-services/endpoints/`))) leaks.push('credential request body')
    })
    context.on('console', (message) => { if (message.text().includes(input.credential)) leaks.push('credential console') })
  }
  page.on('pageerror', () => { errors++ })
  await mkdir(visual, { recursive: true, mode: 0o700 })
  stage = 'unauthorized deep link'
  await page.goto(`${origin}/account/preferences`)
  await page.getByRole('heading', { name: 'Sign in', exact: true }).waitFor()
  assert.equal(new URL(page.url()).pathname, '/sign-in')
  assert.equal(await page.locator('.workbench').count(), 0)
  await checkA11y(page)
  assert.ok(await page.getByRole('heading', { name: 'Sign in', exact: true }).evaluate((h) =>
    document.activeElement === h && getComputedStyle(h).outlineStyle === 'none'))
  await page.keyboard.press('Tab')
  assert.ok(await page.getByRole('textbox', { name: 'Username' }).evaluate((el) => el.matches(':focus-visible')))
  const toggle = page.getByRole('button', { name: 'Show or hide password', exact: true })
  await page.keyboard.press('Tab')
  await page.keyboard.press('Tab')
  assert.ok(await toggle.evaluate((el) => document.activeElement === el && el.matches(':focus-visible') && getComputedStyle(el).outlineStyle === 'solid'))
  await page.keyboard.press('Space')
  assert.equal(await page.locator('input[name=password]').getAttribute('type'), 'text')
  await page.keyboard.press('Space')
  assert.equal(await page.locator('input[name=password]').getAttribute('type'), 'password')
  await page.screenshot({ path: `${visual}/sign-in-en-light-1440x900.png` })

  stage = 'fragment scrub and non-consumption'
  await page.goto(`${origin}/setup#proof=${input.proof}`)
  await page.getByText('Setup proof received from your link.').waitFor()
  assert.equal(new URL(page.url()).hash.length, 0)
  assert.equal(posts.length, 0)
  assert.equal(leaks.length, 0)
  assert.ok(await page.evaluate((proof) => !document.documentElement.outerHTML.includes(proof)
     && !JSON.stringify(history.state).includes(proof), input.proof))
  await checkA11y(page)
  await page.screenshot({ path: `${visual}/setup-en-light-1440x900.png` })
  await skipToEntry(page)
  await page.getByText('Setup proof received from your link.').waitFor()

  stage = 'same-document proof replacement and uncertain setup recovery'
  await page.evaluate(() => { location.hash = 'proof=invalid' })
  await page.locator('input[name=proof]').waitFor()
  await page.evaluate((proof) => { location.hash = `proof=${proof}` }, input.proof)
  await page.getByText('Setup proof received from your link.').waitFor()
  assert.equal(new URL(page.url()).hash.length, 0)
  async function fillSetup(confirm) {
    await page.getByRole('textbox', { name: 'Username' }).fill(user)
    await page.locator('input[name=password]').fill(input.password)
    await page.locator('input[name=confirm]').fill(confirm)
  }
  await fillSetup(input.password)
  let firstOperation
  await page.route('**/api/identity/setup', async (route) => {
    firstOperation = route.request().postDataJSON().operation_id
    await route.abort('failed')
  }, { times: 1 })
  await page.getByRole('button', { name: 'Create administrator' }).click()
  await page.getByRole('alert').getByText(/Creation was not confirmed/).waitFor()
  assert.ok(firstOperation && await page.locator('.receipt').textContent() === firstOperation)
  const setupPosts = posts.length
  await page.reload()
  await page.getByRole('alert').getByText(/Creation was not confirmed/).waitFor()
  assert.equal(await page.locator('.receipt').textContent(), firstOperation)
  assert.equal(posts.length, setupPosts)
  await page.getByRole('button', { name: /Resume only if/ }).click()
  await page.locator('input[name=proof]').fill(input.proof)

  stage = 'setup confirmation and separate sign-in'
  await fillSetup('Not the same password')
  await page.getByRole('button', { name: 'Create administrator' }).click()
  await page.getByText('The passwords do not match.').waitFor()
  assert.equal(posts.length, setupPosts)
  await page.locator('input[name=confirm]').fill(input.password)
  const setup = page.waitForResponse((response) => response.url().endsWith('/identity/setup'))
  await page.getByRole('button', { name: 'Create administrator' }).click()
  const setupResult = await setup
  assert.equal(setupResult.status(), 204)
  assert.equal(setupResult.request().postDataJSON().operation_id, firstOperation)
  await page.getByRole('heading', { name: 'Administrator created' }).waitFor()
  assert.equal((await context.cookies()).some(({ name }) => name === 'ksrag-test-session'), false)
  await page.getByRole('link', { name: 'Sign in', exact: true }).click()

  stage = 'sign-in rejection and current account'
  async function signIn(password, expected) {
    await page.getByRole('textbox', { name: /Username|Имя пользователя/ }).fill(user)
    await page.locator('input[name=password]').fill(password)
    const login = page.waitForResponse((response) => response.url().endsWith('/identity/login'))
    await page.getByRole('button', { name: /^(Sign in|Вход)$/ }).click()
    assert.equal((await login).status(), expected)
  }
  await signIn('An intentionally incorrect passphrase', 401)
  await page.getByRole('alert').getByText('The username or password was not accepted.').waitFor()
  await signIn(input.password, 200)
  await page.getByRole('heading', { name: 'My account' }).waitFor()
  await page.locator('.canonical-login').getByText(username, { exact: true }).waitFor()
  await page.getByText('Administrator', { exact: true }).waitFor()
  const cookie = (await context.cookies()).find(({ name }) => name === 'ksrag-test-session')
  assert.ok(cookie?.httpOnly && !cookie.secure && cookie.path === '/' && cookie.sameSite === 'Lax' && cookie.expires === -1)
  assert.equal(await page.evaluate(() => document.cookie.includes('ksrag-test-session')), false)
  assert.equal(posts.filter((url) => url.endsWith('/activity')).length, 0)
  const secondary = page.getByRole('button', { name: 'Sign out', exact: true })
  assert.notEqual(await secondary.evaluate((el) => getComputedStyle(el).color), 'rgb(255, 255, 255)')
  await checkA11y(page)
  await page.screenshot({ path: `${visual}/account-en-light-1440x900.png` })
  console.error('PASS protected deep link, non-consuming fragment, validation, setup, sign-in and current account')

  if (process.argv.includes('--verification-only')) {
    await verifyCandidateWorkflow({ page, checkLayout, checkA11y, baseUrl: input.verification_base_url, password: input.password,
      stage: (name) => { stage = name }, fixture: async (method) => {
        process.stdout.write(method + '\n')
        return JSON.parse((await messages.next()).value)
      } })
    assert.equal(errors + leaks.length, 0)
  } else if (process.argv.includes('--models-only')) {
    await verifyModels({ origin, page, context, checkLayout, checkA11y, stage: (name) => { stage = name }, fixture: async (method) => {
      process.stdout.write(method + '\n')
      return JSON.parse((await messages.next()).value)
    } })
    assert.equal(errors + leaks.length, 0)
  } else if (process.argv.includes('--endpoints-only')) {
    const report = (name) => { stage = name }
    const fixture = async (method) => {
      process.stdout.write(method + '\n')
      return JSON.parse((await messages.next()).value)
    }
    await verifyEndpoints({ origin, page, context, checkLayout, checkA11y, credential: input.credential, stage: report, fixture,
      verifyExemplars: ({ detailRoute, name }) => verifyR2Exemplars({ page, context, origin, detailRoute, name, viewports, stage: report, fixture, checkLayout, checkA11y }) })
    assert.equal(errors + leaks.length, 0)
  } else if (process.argv.includes('--pools-only')) {
    await verifyPools({ origin, page, context, checkLayout, checkA11y, stage: (name) => { stage = name }, fixture: async (method) => {
      process.stdout.write(method + '\n')
      return JSON.parse((await messages.next()).value)
    } })
    assert.equal(errors + leaks.length, 0)
  } else if (process.argv.includes('--links-only')) {
    const browser = await chromium.launch({ executablePath: input.chromium })
    try {
      await verifyAdminLinks({ origin, page, context, browser, adminLogin: user, adminPassword: input.password, checkLayout, checkA11y,
        stage: (name) => { stage = name }, requestFixture: async (method) => {
          process.stdout.write(method + '\n')
          return JSON.parse((await messages.next()).value)
        } })
    } finally { await browser.close() }
  } else {
  await verifyProfile({ page, checkLayout, checkA11y, admin: true, reportStage: (name) => { stage = name } })

  stage = 'keyboard navigation, persistence and activity'
  const touchesBeforeKeyboard = posts.filter((url) => url.endsWith('/activity')).length
  await page.reload()
  await page.getByRole('heading', { name: 'My account' }).waitFor()
  await page.keyboard.press('Shift+Tab')
  const menu = page.getByRole('button', { name: /Account menu/ })
  const touch = page.waitForResponse((response) => response.url().endsWith('/identity/activity') && response.status() === 204)
  await menu.focus()
  await page.keyboard.press('Enter')
  await page.getByRole('menuitem', { name: 'Sign out' }).waitFor()
  await page.waitForFunction(() => !!document.activeElement?.closest('[role=menu]'))
  await page.keyboard.press('Escape')
  await page.getByRole('menuitem', { name: 'Sign out' }).waitFor({ state: 'hidden' })
  await page.waitForFunction(() => document.activeElement?.classList.contains('account-trigger'))
  await touch
  await page.getByRole('navigation', { name: 'Primary navigation' }).getByRole('link', { name: 'Preferences' }).click()
  await page.getByRole('heading', { name: 'Preferences' }).waitFor()
  assert.equal(await page.getByRole('heading', { name: 'Preferences' }).evaluate((el) => document.activeElement === el), true)
  await choose(page, 'Appearance', 'Dark')
  await choose(page, 'Language', 'Русский')
  await page.getByRole('heading', { name: 'Настройки интерфейса' }).waitFor()
  assert.equal(posts.filter((url) => url.endsWith('/activity')).length, touchesBeforeKeyboard + 1)
  await page.reload()
  await page.getByRole('heading', { name: 'Настройки интерфейса' }).waitFor()
  assert.deepEqual(await page.evaluate(() => [document.documentElement.lang, document.documentElement.dataset.mantineColorScheme]), ['ru', 'dark'])
  const registryPreferences = ['models', 'pools'].map((kind) => `ks-workbench:${kind}-detail`)
  assert.deepEqual(await page.evaluate(() => Object.keys(localStorage).sort()), [
    'ks-workbench:appearance', 'ks-workbench:language', 'ks-workbench:shell-explorer', ...registryPreferences,
  ].sort())
  assert.deepEqual(await page.evaluate((keys) => keys.map((key) => JSON.parse(localStorage.getItem(key))), registryPreferences),
    registryPreferences.map(() => ({ version: 1, width: 360, open: true })))
  assert.equal(await page.evaluate(() => sessionStorage.length), 0)
  await checkA11y(page)
  await page.screenshot({ path: `${visual}/preferences-ru-dark-1440x900.png` })

  stage = 'visual matrix and responsive layout'
  await page.getByRole('navigation', { name: 'Основная навигация' }).getByRole('link', { name: 'Моя учётная запись' }).click()
  await page.getByRole('heading', { name: 'Моя учётная запись' }).waitFor()
  for (const [width, height] of viewports) {
    await page.setViewportSize({ width, height })
    await checkLayout(page)
    assert.ok(await page.locator('.topbar').evaluate((node) => node.getBoundingClientRect().bottom <= innerHeight))
    await page.screenshot({ path: `${visual}/account-ru-dark-${width}x${height}.png` })
  }
  await checkA11y(page)
  await page.setViewportSize({ width: 1440, height: 900 })
  const worker = context.serviceWorkers()[0] ?? await context.waitForEvent('serviceworker')
  async function zoom(factor) {
    assert.equal(await worker.evaluate(async (value) => {
      const [tab] = await chrome.tabs.query({ active: true })
      await chrome.tabs.setZoom(tab.id, value)
      return chrome.tabs.getZoom(tab.id)
    }, factor), factor)
  }
  await zoom(2)
  await page.waitForFunction(() => devicePixelRatio === 2 && innerWidth === 720)
  await checkLayout(page)
  await checkA11y(page)
  await page.screenshot({ path: `${visual}/account-ru-dark-zoom200.png` })
  await zoom(1)
  await page.setViewportSize({ width: 390, height: 844 })
  await page.getByRole('button', { name: 'Показать навигацию' }).click()
  await page.getByRole('navigation', { name: 'Основная навигация' }).getByRole('link', { name: 'Настройки интерфейса' }).click()
  await choose(page, 'Оформление', 'Светлое')
  await checkLayout(page)
  await checkA11y(page)
  await page.screenshot({ path: `${visual}/preferences-ru-light-390x844.png` })
  console.error('PASS keyboard/menu focus, coalesced activity, preferences reload, responsive matrix and axe checks')

  stage = 'cross-tab logout and uncertain network response'
  const peer = await context.newPage()
  await peer.goto(`${origin}/account`)
  await peer.getByRole('heading', { name: 'Моя учётная запись' }).waitFor()
  await page.bringToFront()
  await page.getByRole('button', { name: 'Показать навигацию' }).click()
  await page.getByRole('navigation', { name: 'Основная навигация' }).getByRole('link', { name: 'Моя учётная запись' }).click()
  await page.route('**/api/identity/logout', (route) => route.abort('failed'))
  await page.getByRole('button', { name: 'Выйти', exact: true }).click()
  await page.getByRole('heading', { name: 'Выход не подтверждён' }).waitFor()
  assert.equal(await page.locator('.canonical-login').count(), 0)
  await page.unroute('**/api/identity/logout')
  await page.getByRole('button', { name: 'Повторить попытку' }).click()
  await page.getByRole('heading', { name: 'Моя учётная запись' }).waitFor()
  const savedOnExit = 'saved-on-exit@example.test'
  await page.locator('input[name=contact_email]').fill(savedOnExit)
  const logout = page.waitForResponse((response) => response.url().endsWith('/identity/logout'))
  await page.getByRole('button', { name: 'Выйти', exact: true }).click()
  await page.getByRole('button', { name: 'Сохранить и выйти', exact: true }).click()
  assert.equal((await logout).status(), 204)
  await page.getByText('Вы вышли из учётной записи в этом браузере.').waitFor()
  await peer.bringToFront()
  await peer.getByRole('heading', { name: 'Вход', exact: true }).waitFor()
  assert.equal(await peer.locator('.workbench').count(), 0)
  await peer.close()

  stage = 'server-enforced expiry and unauthorized history navigation'
  await page.bringToFront()
  await signIn(input.password, 200)
  await page.getByRole('heading', { name: 'Моя учётная запись' }).waitFor()
  assert.equal(await page.locator('input[name=contact_email]').inputValue(), savedOnExit)
  process.stdout.write('expire-session\n')
  assert.equal((await messages.next()).value, 'expired')
  // Remain in the current document: a passive authorization read must remove expired UI.
  const before = posts.filter((url) => url.endsWith('/activity')).length
  await page.getByRole('heading', { name: 'Вход', exact: true }).waitFor({ timeout: 26_000 })
  assert.equal(posts.filter((url) => url.endsWith('/activity')).length, before)
  assert.equal(await page.locator('.workbench').count(), 0)
  await page.goto(`${origin}/account/preferences`)
  await page.getByRole('heading', { name: 'Вход', exact: true }).waitFor()
  await page.screenshot({ path: `${visual}/sign-in-ru-light-390x844.png` })
  await page.goto(`${origin}/setup`)
  await page.locator('input[name=proof]').waitFor()
  assert.equal(await page.evaluate(() => document.querySelector('[name=proof]').value.length), 0)
  await page.screenshot({ path: `${visual}/setup-ru-light-390x844.png` })
  stage = 'cross-tab invalidation during a rejected sign-in'
  await page.goto(`${origin}/sign-in`)
  const winner = await context.newPage()
  await winner.goto(`${origin}/sign-in`)
  let enterRoute, releaseRoute
  const entered = new Promise((resolve) => { enterRoute = resolve })
  const release = new Promise((resolve) => { releaseRoute = resolve })
  await page.route('**/api/identity/login', async (route) => {
    const response = await route.fetch()
    enterRoute(response.status())
    await release
    await route.fulfill({ response })
  }, { times: 1 })
  await page.getByRole('textbox', { name: 'Имя пользователя' }).fill(user)
  await page.locator('input[name=password]').fill('An intentionally incorrect passphrase')
  await page.getByRole('button', { name: 'Вход', exact: true }).click()
  assert.equal(await entered, 401)
  await page.evaluate(() => {
    const channel = new BroadcastChannel('ks-workbench-session')
    window.seenChange = new Promise((resolve) => { channel.onmessage = () => { channel.close(); resolve(true) } })
  })
  await winner.bringToFront()
  await winner.getByRole('textbox', { name: 'Имя пользователя' }).fill(user)
  await winner.locator('input[name=password]').fill(input.password)
  await winner.getByRole('button', { name: 'Вход', exact: true }).click()
  await winner.getByRole('heading', { name: 'Моя учётная запись' }).waitFor()
  assert.equal(await page.evaluate(() => window.seenChange), true)
  // Prove reconciliation without relying on a foreground-triggered session read.
  stage = 'server confirmation after a cross-tab rejected sign-in'
  const delivered = page.waitForResponse((response) => response.url() === `${origin}/api/identity/login`
    && response.status() === 401, { timeout: 15_000 })
  const reconciled = page.waitForResponse((response) => response.url() === `${origin}/api/identity/account`
    && response.request().method() === 'GET', { timeout: 15_000 })
  releaseRoute()
  const [, accountResponse] = await Promise.all([delivered, reconciled])
  assert.equal(accountResponse.status(), 200)
  await page.bringToFront()
  await page.getByRole('heading', { name: 'Моя учётная запись' }).waitFor()
  await winner.close()
  await page.locator('input[name=display_name]').fill('Discarded synthetic profile draft')
  await page.locator('.account-trigger').click()
  await page.getByRole('menuitem', { name: 'Выйти', exact: true }).click()
  await page.getByRole('button', { name: 'Отменить изменения и выйти', exact: true }).click()
  await page.getByRole('heading', { name: 'Вход', exact: true }).waitFor()

  stage = 'accepted login without an established browser session'
  await page.route('**/api/identity/account', async (route) => {
    await context.clearCookies()
    await route.fulfill({ status: 401, contentType: 'application/json', body: '{"status":"not-authenticated"}' })
  }, { times: 1 })
  await signIn(input.password, 200)
  await page.getByRole('alert').getByText(/Данные входа приняты, но браузер не установил сеанс/).waitFor()
  assert.equal(leaks.length + errors, 0)
  console.error('PASS durable logout, failed logout recovery, cross-tab denial, expired session and protected deep links')
  await verifyAccountEntry({ origin, context, page, chromium: input.chromium, checkLayout, checkA11y,
    viewports, adminLogin: user, adminPassword: input.password, reportStage: (name) => { stage = name }, requestFixture: async (method) => {
      process.stdout.write(method + '\n')
      return JSON.parse((await messages.next()).value)
    } })
  }
} catch (error) {
  // Report only a fixed stage and axe rule IDs; errors can contain selectors, payloads or proof-bearing URLs.
  const ruleIds = /^Accessibility rules: [a-z0-9,-]+$/.test(error?.message ?? '') ? ` (${error.message})` : ''
  const testLine = String(error?.stack ?? '').match(/(?:workbench|admin-users|admin-teams|admin-links|users-workbench|profile|account-entry|controls|model-pools|r2-exemplars|model-endpoints|model-bindings|model-verification)\.mjs:\d+/)?.[0]
  const endpointLine = String(error?.stack ?? '').match(/model-endpoints\.mjs:\d+/)?.[0]
  console.error(`FAIL Workbench browser workflow: ${stage}${ruleIds}${testLine ? ` [${testLine}]` : ''}${endpointLine && endpointLine !== testLine ? ` [${endpointLine}]` : ''}`)
  if (process.argv.includes('--endpoints-only') && page) {
    // Only the isolated synthetic slot; never dump page text, payloads, or browser console.
    const states = await page.locator('.section-nav a').evaluateAll(nodes => nodes.map(node => ({ active: node.matches('[aria-current="page"]'), visible: !!node.getClientRects().length }))).catch(() => [])
    const modal = await page.getByRole('dialog').count().catch(() => -1)
    const route = new URL(page.url()).pathname
    const ui = await page.evaluate(() => [document.documentElement.lang, document.documentElement.dataset.mantineColorScheme, !!document.querySelector('.workbench')]).catch(() => [])
    console.error('R2 browser failure state:', JSON.stringify({ states, modal, route, ui, error: error?.name }))
  }
  process.exitCode = 1
} finally {
  await context?.close()
  protocol.close()
  process.stdin.pause()
}
