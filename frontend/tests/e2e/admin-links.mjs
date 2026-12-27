import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import { choose } from './controls.mjs'

export async function verifyAdminLinks({ origin, page, context, browser, adminLogin, adminPassword, checkLayout, checkA11y, stage, requestFixture }) {
  const visual = '.runtime/s033/visual'
  await mkdir(visual, { recursive: true, mode: 0o700 })
  const api = `${origin}/api/identity`
  const path = `${origin}/admin/invitations`
  const password = 'Synthetic invited browser password 03'
  const replacement = 'Synthetic recovered browser password 03'
  const username = 'browser-invite-03'
  const teamName = 'Invitation team — Реальная команда'
  const allProofs = []
  const leaks = []
  function inspectRequest(request) {
    const body = request.postData() ?? ''
    const route = new URL(request.url())
    for (const { proof, endpoint } of allProofs) {
      if (request.url().includes(proof) || Object.values(request.headers()).some((value) => value.includes(proof))) leaks.push('transport')
      if (body.includes(proof) && (request.method() !== 'POST' || route.origin !== origin || route.pathname !== endpoint)) leaks.push('body')
    }
  }
  function inspectConsole(message) {
    if (allProofs.some(({ proof }) => message.text().includes(proof))) leaks.push('console')
  }
  const invitee = await browser.newContext({ locale: 'en-US', viewport: { width: 1440, height: 900 } })
  const guest = await invitee.newPage()
  for (const device of [context, invitee]) { device.on('request', inspectRequest); device.on('console', inspectConsole) }
  let entryPosts = 0
  invitee.on('request', (req) => {
    if (req.method() === 'POST' && /\/api\/identity\/(register|recover)$/.test(req.url())) entryPosts++
  })
  const button = (label, root = page) => root.getByRole('button', { name: label, exact: true })
  const dialog = (label) => page.getByRole('dialog', { name: label, exact: true })
  const row = (label) => page.locator('.link-record').filter({ hasText: label })
  const fields = async (target, pass) => {
    await target.locator('input[name=username]').fill(username)
    await target.locator('input[name=password]').fill(pass)
    await target.locator('input[name=confirm]').fill(pass)
  }
  const scrubbed = async (target, proof) => assert.equal(await target.evaluate((secret) =>
    !location.hash && !JSON.stringify(history.state).includes(secret) && !JSON.stringify({ local: localStorage, session: sessionStorage }).includes(secret)
    && !document.documentElement.outerHTML.includes(secret), proof), true)
  const aligned = async (input, control) => {
    const [field, action] = await Promise.all([input.boundingBox(), control.boundingBox()])
    assert.ok(field && action && Math.abs(field.height - action.height) <= 1 && Math.abs(field.y - action.y) <= 1,
      `Control heights: input ${field?.height}, button ${action?.height}`)
  }
  const bounded = async (surface) => {
    await surface.waitFor()
    const box = await surface.boundingBox()
    assert.ok(box && box.width <= 1200, `Content width at 3440px: ${box?.width}`)
  }
  async function share(kind) {
    const result = dialog('Share one-time link')
    const field = result.getByRole('textbox', { name: 'One-time link' })
    const link = await field.inputValue()
    if (kind === 'register') await page.screenshot({ path: `${visual}/share-invitation-masked.png`, mask: [field] })
    const expected = kind === 'register' ? '/register' : '/recover'
    const parsed = new URL(link)
    assert.equal(parsed.origin === origin && parsed.pathname === expected && /^#proof=[A-Za-z0-9_-]{43}$/.test(parsed.hash), true)
    allProofs.push({ proof: parsed.hash.slice(7), endpoint: `/api/identity/${kind}` })
    await button('Copy link', result).press('Enter')
    await result.getByText('Link copied.', { exact: true }).waitFor()
    assert.equal(await page.evaluate(async (value) => (await navigator.clipboard.readText()) === value, link), true)
    await button('Done', result).click()
    await field.waitFor({ state: 'detached' })
    await scrubbed(page, parsed.hash.slice(7))
    return link
  }
  try {
    stage('Invitations: ordinary-role deep-link denial and admin explorer')
    await page.bringToFront()
    await page.goto(`${origin}/account/preferences`)
    const russian = page.getByRole('combobox', { name: 'Язык', exact: true })
    const english = page.getByRole('combobox', { name: 'Language', exact: true })
    await russian.or(english).waitFor()
    if (await russian.isVisible()) await choose(page, 'Язык', 'English')
    await choose(page, 'Appearance', 'Light')
    const token = (await (await page.request.get(`${api}/account`)).json()).session.csrf
    const fixtureTeam = await page.request.post(`${api}/admin/teams`, { data: { name: teamName }, headers: {
      Origin: origin, 'X-KSRAG-Request': 'identity', 'X-KSRAG-CSRF': token,
    } })
    const duplicateTeam = await page.request.post(`${api}/admin/teams`, { data: { name: teamName }, headers: {
      Origin: origin, 'X-KSRAG-Request': 'identity', 'X-KSRAG-CSRF': token,
    } })
    assert.equal(duplicateTeam.status(), 201)
    const duplicateId = (await duplicateTeam.json()).id
    assert.equal(fixtureTeam.status(), 201)
    const teamId = (await fixtureTeam.json()).id
    stage('Teams: readable ultrawide table, human team names and aligned search')
    await page.setViewportSize({ width: 3440, height: 1100 })
    await page.goto(`${origin}/admin/teams`)
    await page.getByRole('heading', { name: 'Teams', exact: true }).waitFor()
    const teamLink = page.getByRole('link', { name: teamName, exact: true }).and(page.locator(`[href="/admin/teams/${teamId}"]`))
    await teamLink.waitFor()
    assert.equal((await teamLink.textContent()).includes(teamId.slice(0, 8)), false)
    await bounded(page.locator('.teams-directory'))
    await aligned(page.getByRole('textbox', { name: 'Search teams by name' }), button('Search'))
    stage('Users: readable ultrawide table in the full workspace and aligned search')
    await page.goto(`${origin}/admin/users`)
    await page.getByRole('heading', { name: 'Users', exact: true }).waitFor()
    await bounded(page.locator('.users-table table'))
    const split = await page.locator('.users-workspace').boundingBox()
    assert.ok(split && split.x + split.width >= 3438, 'Users workspace reaches the right edge')
    await aligned(page.getByRole('textbox', { name: 'Find users' }), button('Search'))
    await page.screenshot({ path: `${visual}/users-en-light-3440.png` })
    stage('Invitations: readable ultrawide ledger and aligned filter toolbar')
    const nav = page.getByRole('link', { name: 'Invitations', exact: true })
    if (!await nav.isVisible()) await button('Show navigation').click()
    await nav.click()
    await page.getByRole('heading', { name: 'Invitations', exact: true }).waitFor()
    await bounded(page.locator('.links-lead:visible'))
    await aligned(page.getByRole('combobox', { name: 'Filter by status' }), button('Refresh'))
    await page.setViewportSize({ width: 1440, height: 900 })
    await checkA11y(page)
    await context.grantPermissions(['clipboard-read', 'clipboard-write'], { origin })

    stage('Invitations: issue with team and deadline, keyboard copy, no re-display')
    await button('Create invitation').press('Enter')
    const issue = dialog('Create invitation')
    await issue.getByRole('textbox', { name: 'Username' }).fill(username)
    await issue.getByRole('textbox', { name: 'Lifetime (minutes)' }).fill('15')
    const teams = issue.getByRole('textbox', { name: 'Search teams by name' })
    await aligned(teams, button('Search', issue))
    await teams.fill(teamName)
    await teams.press('Enter')
    const original = issue.locator('.link-choices li').filter({ has: page.locator(`[href="/admin/teams/${teamId}"]`) })
    await original.getByRole('link', { name: /View roster/ }).waitFor()
    assert.equal(await issue.locator(`[href="/admin/teams/${duplicateId}"]`).getAttribute('target'), '_blank')
    await original.getByRole('button', { name: new RegExp(teamName) }).press('Enter')
    const clearTeam = button('Clear selection', issue)
    await page.waitForFunction((node) => document.activeElement === node, await clearTeam.elementHandle())
    await checkA11y(page)
    await page.screenshot({ path: `${visual}/invitation-draft-en-light.png` })
    await button('Create invitation', issue).click()
    const link = await share('register')
    await row(username).getByText('Pending', { exact: true }).waitFor()
    await page.setViewportSize({ width: 3440, height: 1100 })
    await bounded(page.locator('.link-records:visible'))
    await page.setViewportSize({ width: 1440, height: 900 })
    assert.equal(await row(username).getByText(new RegExp(teamName)).count(), 1)

    stage('Invitations: actual non-consuming invitee open, registration, separate sign-in and audit')
    await guest.goto(link)
    await guest.getByText('One-time code received from your link.').waitFor()
    assert.equal(entryPosts, 0)
    await scrubbed(guest, allProofs[0].proof)
    await fields(guest, password)
    await button('Create account', guest).click()
    await guest.getByRole('heading', { name: 'Account created', exact: true }).waitFor()
    assert.equal((await guest.request.get(`${api}/account`)).status(), 401)
    await guest.getByRole('link', { name: 'Sign in', exact: true }).click()
    await guest.locator('input[name=username]').fill(username)
    await guest.locator('input[name=password]').fill(password)
    await button('Sign in', guest).click()
    await guest.getByRole('heading', { name: 'My account', exact: true }).waitFor()
    const recipient = await (await guest.request.get(`${api}/account`)).json()
    assert.equal(recipient.account.role, 'user')
    await guest.goto(path)
    await guest.getByRole('heading', { name: 'Administration unavailable' }).waitFor()
    await page.bringToFront()
    await row(username).getByText('Accepted', { exact: true }).waitFor({ timeout: 12000 })
    const actions = row(username).getByRole('button', { name: /Actions for link/ })
    await row(username).getByText(username, { exact: true }).click({ button: 'right' })
    const historyCommand = page.getByRole('menuitem', { name: 'History', exact: true })
    await historyCommand.waitFor()
    await page.screenshot({ path: `${visual}/ledger-context-en-light.png` })
    assert.equal(await page.getByRole('menuitem', { name: 'Revoke link', exact: true }).count(), 0)
    await page.keyboard.press('Escape')
    await historyCommand.waitFor({ state: 'hidden' })
    await page.waitForFunction((node) => document.activeElement === node, await actions.elementHandle())
    await actions.press('Shift+F10')
    await historyCommand.press('Enter')
    await dialog('History').getByText('Accepted', { exact: true }).waitFor()
    await dialog('History').getByText('review-operator-01', { exact: true }).waitFor()
    await page.screenshot({ path: `${visual}/audit-en-light.png` })
    await page.keyboard.press('Escape')
    await page.waitForFunction((node) => document.activeElement === node, await actions.elementHandle())

    stage('Invitations: committed-but-unacknowledged issuance, reconcile and revoke')
    await button('Create invitation').click()
    await issue.getByRole('textbox', { name: 'Username' }).fill('lost-browser-link')
    let receiptId
    await page.route('**/api/identity/admin/invitations/issue', async (route) => {
      const response = await route.fetch()
      assert.equal(response.status(), 201)
      receiptId = route.request().postDataJSON().id
      await route.abort('failed')
    }, { times: 1 })
    await button('Create invitation', issue).click()
    await issue.getByText(/The result was not confirmed/).waitFor()
    assert.equal(await dialog('Share one-time link').count(), 0)
    assert.equal(await issue.locator('code').textContent(), receiptId)
    await button('Done', issue).click()
    const reconcile = page.getByRole('complementary', { name: 'Unconfirmed issuance' })
    await reconcile.getByText('Pending', { exact: true }).waitFor()
    await button('Revoke link', reconcile).click()
    const revoke = dialog('Revoke link')
    await revoke.getByText(/cannot undo a completed registration/).waitFor()
    await button('Revoke link', revoke).click()
    await row('lost-browser-link').getByText('Revoked', { exact: true }).waitFor()
    await page.waitForFunction((node) => document.activeElement === node, await button('Refresh').elementHandle())
    await choose(page, 'Filter by status', 'Revoked')
    await row(username).waitFor({ state: 'hidden' })
    stage('Invitations: logout wins after commit; re-login restores only the reconciliation reference')
    await button('Create invitation').click()
    await issue.getByRole('textbox', { name: 'Username' }).fill('session-lost-invite')
    let interruptedId
    await page.route('**/api/identity/admin/invitations/issue', async (route) => {
      const response = await route.fetch()
      assert.equal(response.status(), 201)
      interruptedId = route.request().postDataJSON().id
      const logout = await page.request.post(`${api}/logout`, { data: {}, headers: {
        Origin: origin, 'X-KSRAG-Request': 'identity', 'X-KSRAG-CSRF': token,
      } })
      assert.equal(logout.status(), 204)
      await route.fulfill({ status: 401, json: { status: 'not-authenticated' } })
    }, { times: 1 })
    await button('Create invitation', issue).click()
    await page.getByRole('heading', { name: 'Sign in', exact: true }).waitFor()
    await page.locator('input[name=username]').fill(adminLogin)
    await page.locator('input[name=password]').fill(adminPassword)
    await button('Sign in').click()
    await page.getByRole('heading', { name: 'My account', exact: true }).waitFor()
    await page.goto(path)
    await reconcile.getByText('Pending', { exact: true }).waitFor()
    assert.equal(await reconcile.locator('code').textContent(), interruptedId)
    assert.equal(await dialog('Share one-time link').count(), 0)
    await button('Revoke link', reconcile).click()
    await button('Revoke link', revoke).click()
    await row('session-lost-invite').getByText('Revoked', { exact: true }).waitFor()
    await choose(page, 'Filter by status', 'Revoked')
    await page.getByRole('link', { name: 'Account recovery' }).click()

    stage('Recovery: fresh password, selected ordinary target, one-time copy and reset')
    await requestFixture('expire-admin-freshness')
    await button('Create recovery link').click()
    const reset = dialog('Create recovery link')
    const find = reset.getByRole('textbox', { name: 'Find user by username or name' })
    await find.fill(username); await find.press('Enter')
    await reset.getByRole('button', { name: username, exact: true }).click()
    const current = reset.locator('input[name=password]')
    if (!await current.isVisible()) await button('Create recovery link', reset).click()
    await current.fill(adminPassword)
    await button('Confirm password', reset).click()
    await current.waitFor({ state: 'hidden' })
    await page.screenshot({ path: `${visual}/recovery-target-en-light.png` })
    await button('Create recovery link', reset).click()
    await page.bringToFront()
    const recoveryLink = await share('recover')
    await row(username).getByText('Pending', { exact: true }).waitFor()
    const receiver = await browser.newContext({ locale: 'en-US' })
    receiver.on('request', inspectRequest)
    receiver.on('console', inspectConsole)
    try {
      const resetPage = await receiver.newPage()
      await resetPage.goto(recoveryLink)
      await resetPage.getByText('One-time code received from your link.').waitFor()
      await scrubbed(resetPage, allProofs[1].proof)
      await fields(resetPage, replacement)
      await button('Reset password', resetPage).click()
      await resetPage.getByRole('heading', { name: 'Password reset', exact: true }).waitFor()
      assert.equal((await guest.request.get(`${api}/account`)).status(), 401)
      assert.equal((await resetPage.request.get(`${api}/account`)).status(), 401)
    } finally { await receiver.close() }
    await row(username).getByText('Password reset', { exact: true }).waitFor({ timeout: 12000 })
    await page.getByRole('link', { name: 'Invitation links' }).click()
    await row('lost-browser-link').getByText('Revoked', { exact: true }).waitFor()
    assert.equal(await row(username).count(), 0)
    await choose(page, 'Filter by status', 'All statuses')
    await row(username).getByText('Accepted', { exact: true }).waitFor()
    await page.screenshot({ path: `${visual}/ledger-en-light.png` })

    stage('Users: team membership visible and linked after invitation redemption')
    await page.setViewportSize({ width: 3440, height: 1100 })
    await page.goto(`${origin}/admin/users/${recipient.account.id}`)
    await page.getByRole('heading', { name: 'Team memberships' }).waitFor()
    const detail = await page.locator('#users-detail').boundingBox()
    assert.ok(detail && detail.x + detail.width >= 3438, 'User details reach the right edge')
    await bounded(page.locator('.users-table table'))
    await page.screenshot({ path: `${visual}/users-with-details-en-light-3440.png` })
    const membership = page.getByRole('link', { name: teamName, exact: true })
    assert.equal(await membership.getAttribute('href'), `/admin/teams/${teamId}`)
    await membership.click()
    await page.getByRole('heading', { name: teamName, exact: true }).waitFor()
    await page.locator('.team-members').waitFor()
    await bounded(page.locator('.team-members'))
    await page.setViewportSize({ width: 1440, height: 900 })

    stage('Invitations: Russian dark narrow layout, zoom and proof-free DOM/storage')
    await page.goto(`${origin}/account/preferences`)
    await choose(page, 'Appearance', 'Dark'); await choose(page, 'Language', 'Русский')
    await page.goto(path)
    await page.setViewportSize({ width: 390, height: 844 })
    await page.getByRole('heading', { name: 'Приглашения', exact: true }).waitFor()
    await row(username).getByText('Принято', { exact: true }).waitFor()
    await checkLayout(page); await checkA11y(page)
    await page.screenshot({ path: `${visual}/ledger-ru-dark-390.png` })
    await page.setViewportSize({ width: 1440, height: 900 })
    await page.bringToFront()
    const worker = context.serviceWorkers()[0] ?? await context.waitForEvent('serviceworker')
    const zoom = (value) => worker.evaluate(async (factor) => { const [tab] = await chrome.tabs.query({ active: true }); await chrome.tabs.setZoom(tab.id, factor); return chrome.tabs.getZoom(tab.id) }, value)
    assert.equal(await zoom(2), 2)
    await page.waitForFunction(() => devicePixelRatio === 2 && innerWidth === 720)
    await checkLayout(page); await checkA11y(page)
    assert.equal(await zoom(1), 1)
    for (const { proof } of allProofs) await scrubbed(page, proof)
    assert.equal(leaks.length, 0)
    console.error('PASS invitations and recovery: admin-to-invitee, clipboard, freshness, revocation, audit, lost result, localization, zoom and axe')
  } finally {
    for (const device of [context, invitee]) { device.off('request', inspectRequest); device.off('console', inspectConsole) }
    await invitee.close()
  }
}
