import { verifyAdminLinks } from './admin-links.mjs'
import { verifyAdminTeams } from './admin-teams.mjs'
import { choose, skipToEntry } from './controls.mjs'
import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import { chromium as playwright } from 'playwright-core'

import { verifyAdminUsers } from './admin-users.mjs'
import { verifyProfile } from './profile.mjs'

const mainUser = 'review-member-01'
const otherUser = 'review-member-02'
const newPass = 'Synthetic change e\u0301 пароль 15+   '
const wrongPass = 'An intentionally incorrect password 15+'
const visual = '.runtime/s023-visual'

export async function verifyAccountEntry({ origin, context, page, chromium, checkLayout, checkA11y, viewports, reportStage, requestFixture, adminLogin, adminPassword }) {
  const invite = await requestFixture('invite-ordinary')
  const otherInvite = await requestFixture('invite-other')
  const protectedValues = [invite.proof, otherInvite.proof, invite.password, otherInvite.password, newPass]
  const leaks = []
  const mutations = []
  const seenProofs = new Set()
  const proofRoutes = new Map([[invite.proof, '/api/identity/register'], [otherInvite.proof, '/api/identity/register']])
  const contains = (text) => protectedValues.some((value) => text.includes(value))
  const consoleCheck = (message) => { if (contains(message.text())) leaks.push('console') }
  const listen = (request) => {
    const url = new URL(request.url())
    if (contains(request.url()) || Object.values(request.headers()).some(contains)) leaks.push('request URL or header')
    if (request.method() === 'POST' && url.origin === origin && url.pathname.startsWith('/api/identity/')) mutations.push(url.pathname)
    const data = request.postData()
    if (!data || !contains(data)) return
    if (url.origin !== origin || request.method() !== 'POST') { leaks.push('unexpected body'); return }
    let body
    try { body = JSON.parse(data) } catch { leaks.push('non-JSON body'); return }
    for (const [value, expectedPath] of proofRoutes) {
      if (!data.includes(value)) continue
      if (url.pathname !== expectedPath || body.proof !== value || Object.keys(body).sort().join() !== 'login,password,proof') {
        leaks.push('proof body')
      } else seenProofs.add(value)
    }
    if (protectedValues.some((value) => !proofRoutes.has(value) && data.includes(value)) &&
        !['/api/identity/register', '/api/identity/recover', '/api/identity/login', '/api/identity/change-password', '/api/identity/reauthenticate'].includes(url.pathname)) {
      leaks.push('password body')
    }
  }
  context.on('request', listen)
  context.on('console', consoleCheck)
  const secondary = await playwright.launch({ executablePath: chromium })
  try {
    await mkdir(visual, { recursive: true, mode: 0o700 })
    await page.setViewportSize({ width: 1440, height: 900 })
    await choose(page, 'Язык', 'English')
    async function signIn(tab, username, password, expected) {
      await tab.locator('input[name=username]').fill(username)
      await tab.locator('input[name=password]').fill(password)
      const submit = tab.getByRole('button', { name: 'Sign in', exact: true })
      // Do not start the response deadline until the real login control is usable.
      for (let attempt = 0; ; attempt++) {
        await submit.and(tab.locator(':enabled')).waitFor()
        const completion = tab.waitForResponse((response) => response.url().endsWith('/api/identity/login') && response.request().method() === 'POST')
        await submit.click()
        const response = await completion
        if (response.status() !== 429) {
          assert.equal(response.status(), expected)
          break
        }
        assert.ok(attempt < 4, 'login stayed throttled across retries')
        const retry = Number(response.headers()['retry-after'] ?? 1)
        assert.ok(Number.isInteger(retry) && retry >= 1 && retry <= 300)
        await tab.bringToFront()
        await submit.and(tab.locator(':enabled')).waitFor({ timeout: (retry + 8) * 1000 })
        await tab.locator('input[name=password]').fill(password)
      }
      if (expected === 200) await tab.getByRole('heading', { name: 'My account', exact: true }).waitFor()
      else await tab.getByRole('alert').getByText('The username or password was not accepted.').waitFor()
    }
    async function logout(tab) {
      await tab.goto(`${origin}/account`)
      await tab.getByRole('button', { name: 'Sign out', exact: true }).click()
      await tab.getByRole('heading', { name: 'Sign in', exact: true }).waitFor()
    }
    async function fill(tab, login, password, confirm = password) {
      await tab.locator('input[name=username]').fill(login)
      await tab.locator('input[name=password]').fill(password)
      await tab.locator('input[name=confirm]').fill(confirm)
    }
    async function noStoredProof(tab, proof) {
      assert.equal(new URL(tab.url()).hash.length, 0)
      assert.ok(await tab.evaluate((value) => ![document.documentElement.outerHTML, JSON.stringify(history.state),
        JSON.stringify(sessionStorage), JSON.stringify(localStorage)].some((surface) => surface.includes(value)), proof))
    }
    async function confirmNoSession(tab) {
      assert.equal((await tab.request.get(`${origin}/api/identity/account`)).status(), 401)
    }
    const device = await secondary.newContext({ locale: 'en-US', viewport: { width: 1440, height: 900 } })
    device.on('request', listen)
    device.on('console', consoleCheck)
    device.setDefaultTimeout(7500)
    const peer = await device.newPage()

    reportStage('invitation fragment, role control, separate sign-in')
    await page.goto(`${origin}/register#proof=${invite.proof}`)
    await page.getByText('One-time code received from your link.').waitFor()
    await skipToEntry(page)
    await page.getByText('One-time code received from your link.').waitFor()
    await noStoredProof(page, invite.proof)
    assert.deepEqual(mutations, [])
    assert.equal(await page.locator('input[name=role], input[name=team_id]').count(), 0)
    await checkA11y(page)
    await page.screenshot({ path: `${visual}/register-en-light-1440x900.png` })
    await fill(page, mainUser, invite.password, wrongPass)
    await page.getByRole('button', { name: 'Create account' }).click()
    await page.getByText('The passwords do not match.').waitFor()
    assert.deepEqual(mutations, [])
    await fill(page, mainUser.toUpperCase(), invite.password)
    await page.getByRole('button', { name: 'Create account' }).click()
    await page.getByRole('heading', { name: 'Account created' }).waitFor()
    await confirmNoSession(page)
    await page.getByRole('link', { name: 'Sign in', exact: true }).click()
    await signIn(page, mainUser, invite.password, 200)
    await page.getByText('User', { exact: true }).waitFor()
    const display = await verifyProfile({ page, checkLayout, checkA11y, reportStage })

    reportStage('second invitation commits despite lost browser acknowledgement')
    await peer.goto(`${origin}/register#proof=${otherInvite.proof}`)
    await peer.getByText('One-time code received from your link.').waitFor()
    let committed = false
    await peer.route('**/api/identity/register', async (route) => {
      committed = (await route.fetch()).status() === 204
      await route.abort()
    }, { times: 1 })
    await fill(peer, otherUser, otherInvite.password)
    await peer.getByRole('button', { name: 'Create account' }).click()
    await peer.getByRole('heading', { name: 'Request not confirmed' }).waitFor()
    assert.equal(committed, true)
    await confirmNoSession(peer)
    await peer.getByRole('link', { name: 'Sign in', exact: true }).click()
    await signIn(peer, otherUser, otherInvite.password, 200)

    reportStage('password form clears when passive verification observes another account')
    await page.getByRole('navigation', { name: 'Account navigation' }).getByRole('link', { name: 'Security' }).click()
    await page.locator('input[name=current]').fill(invite.password)
    await page.locator('input[name=password]').fill(newPass)
    await page.locator('input[name=confirm]').fill(newPass)
    const cookie = (await context.cookies(origin)).find((item) => item.name === 'ksrag-test-session')
    const otherCookie = (await device.cookies(origin)).find((item) => item.name === 'ksrag-test-session')
    // Cookie replacement from outside either tab emits no BroadcastChannel message.
    await context.addCookies([otherCookie])
    await page.evaluate(() => window.dispatchEvent(new Event('focus')))
    await page.getByRole('button', { name: `Account menu: ${otherUser}` }).waitFor()
    for (const name of ['current', 'password', 'confirm']) assert.equal(await page.locator(`input[name=${name}]`).inputValue(), '')
    await context.addCookies([cookie])
    await page.evaluate(() => window.dispatchEvent(new Event('focus')))
    await page.getByRole('button', { name: `Account menu: ${display}` }).waitFor()
    await logout(peer)
    await signIn(peer, mainUser, invite.password, 200)
    await peer.getByRole('button', { name: `Account menu: ${display}` }).waitFor()
    assert.equal(await peer.getByLabel('Contact email (optional)').inputValue(), '')
    assert.equal(await peer.locator('.account-trigger .avatar').textContent(), 'ЕИ')
    assert.deepEqual(await peer.evaluate(() => [document.documentElement.lang, document.documentElement.dataset.mantineColorScheme]), ['en', 'light'])

    reportStage('password security render, validations and all-session sign-out')
    await page.getByRole('heading', { name: 'Security', exact: true }).waitFor()
    await page.getByRole('heading', { name: 'Change password', exact: true, level: 2 }).waitFor()
    await checkA11y(page)
    await page.screenshot({ path: `${visual}/security-en-light-1440x900.png` })
    await page.keyboard.press('Tab')
    assert.ok(await page.locator('input[name=current]').evaluate((node) => node === document.activeElement && node.matches(':focus-visible')))
    await page.keyboard.press('Tab')
    const toggle = page.getByRole('button', { name: 'Show or hide current password' })
    assert.ok(await toggle.evaluate((node) => node === document.activeElement && node.matches(':focus-visible')))
    await page.goto(`${origin}/account/preferences`)
    await choose(page, 'Appearance', 'Dark')
    await choose(page, 'Language', 'Русский')
    await page.getByRole('navigation', { name: 'Разделы учётной записи' }).getByRole('link', { name: 'Безопасность' }).click()
    for (const [width, height] of viewports) {
      await page.setViewportSize({ width, height })
      await checkLayout(page)
      await page.screenshot({ path: `${visual}/security-ru-dark-${width}x${height}.png` })
    }
    await page.setViewportSize({ width: 1440, height: 900 })
    await checkA11y(page)
    await page.bringToFront()
    const worker = context.serviceWorkers()[0] ?? await context.waitForEvent('serviceworker')
    const setZoom = (value) => worker.evaluate(async (factor) => {
      const [tab] = await chrome.tabs.query({ active: true })
      await chrome.tabs.setZoom(tab.id, factor)
      return chrome.tabs.getZoom(tab.id)
    }, value)
    assert.equal(await setZoom(2), 2)
    await page.waitForFunction(() => devicePixelRatio === 2 && innerWidth === 720)
    await checkLayout(page)
    await checkA11y(page)
    await page.screenshot({ path: `${visual}/security-ru-dark-zoom200.png` })
    assert.equal(await setZoom(1), 1)
    await page.goto(`${origin}/account/preferences`)
    await choose(page, 'Язык', 'English')
    await page.getByRole('navigation', { name: 'Account navigation' }).getByRole('link', { name: 'Security' }).click()
    const fillChange = async (current, replacement, confirm = replacement) => {
      await page.locator('input[name=current]').fill(current)
      await page.locator('input[name=password]').fill(replacement)
      await page.locator('input[name=confirm]').fill(confirm)
      await page.getByRole('button', { name: 'Change password', exact: true }).click()
    }
    await fillChange(invite.password, 'short')
    await page.getByText('Enter 15–128 characters within the password size limit.').waitFor()
    assert.equal(mutations.filter((path) => path.endsWith('change-password')).length, 0)
    await fillChange(wrongPass, newPass)
    await page.getByText('The current password was not accepted.').waitFor()
    assert.equal((await page.request.get(`${origin}/api/identity/account`)).status(), 200)
    await fillChange(invite.password, newPass, newPass.normalize('NFC'))
    await page.getByText('Password changed. All previous browser sessions ended. Sign in with your new password.').waitFor()
    await confirmNoSession(page)
    await confirmNoSession(peer)
    await peer.evaluate(() => window.dispatchEvent(new Event('focus')))
    await peer.getByRole('heading', { name: 'Sign in', exact: true }).waitFor()
    await signIn(page, mainUser, invite.password, 401)
    await signIn(page, mainUser, newPass, 200)

    reportStage('recovery fragment, wrong username, stale session and new sign-in')
    const recovery = await requestFixture('recover-ordinary')
    protectedValues.push(recovery.proof, recovery.password)
    proofRoutes.set(recovery.proof, '/api/identity/recover')
    const pre = mutations.length
    await peer.getByRole('link', { name: 'Forgot your password?' }).click()
    await peer.getByRole('heading', { name: 'Recover account' }).waitFor()
    await peer.evaluate((proof) => { location.hash = `proof=${proof}` }, recovery.proof)
    await peer.getByText('One-time code received from your link.').waitFor()
    await skipToEntry(peer)
    await peer.getByText('One-time code received from your link.').waitFor()
    await noStoredProof(peer, recovery.proof)
    assert.equal(mutations.length, pre)
    await choose(peer, 'Language', 'Русский')
    await peer.setViewportSize({ width: 390, height: 844 })
    await checkLayout(peer)
    await checkA11y(peer)
    await peer.screenshot({ path: `${visual}/recovery-ru-light-390x844.png` })
    await choose(peer, 'Язык', 'English')
    await fill(peer, otherUser, recovery.password)
    await peer.getByRole('button', { name: 'Reset password' }).click()
    await peer.getByText(/The recovery code or username couldn’t be used/).waitFor()
    await fill(peer, mainUser, recovery.password)
    await peer.getByRole('button', { name: 'Reset password' }).click()
    await peer.getByRole('heading', { name: 'Password reset' }).waitFor()
    await confirmNoSession(peer)
    await confirmNoSession(page)
    await peer.getByRole('link', { name: 'Sign in', exact: true }).click()
    await signIn(peer, mainUser, newPass, 401)
    await signIn(peer, mainUser, recovery.password, 200)
    assert.equal(leaks.length, 0)
    assert.equal(seenProofs.size, proofRoutes.size)
    console.error('PASS invitation, lost acknowledgement, protected form reset, all-session password change and browser recovery')
    await verifyAdminUsers({ origin, context, page, peer, adminLogin, adminPassword, username: mainUser, display,
      userPassword: recovery.password, signIn, checkLayout, checkA11y, viewports, reportStage, requestFixture })
    await verifyAdminTeams({ origin, page, peer, context, username: mainUser, adminPassword, checkLayout, checkA11y,
      stage: reportStage, requestFixture })
    await verifyAdminLinks({ origin, page, context, browser: secondary, adminLogin, adminPassword, checkLayout, checkA11y,
      stage: reportStage, requestFixture })
  } finally {
    context.off('request', listen)
    context.off('console', consoleCheck)
    await secondary.close()
  }
}
