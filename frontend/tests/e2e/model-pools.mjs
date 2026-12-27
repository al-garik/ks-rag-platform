import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import { choose } from './controls.mjs'

const visual = '.runtime/s042a-visual'
const route = '/admin/model-services'
const label = 'Synthetic GPU group'

export async function verifyPools({ origin, page, context, checkLayout, checkA11y, stage, fixture }) {
  const api = `${origin}/api/identity${route}/pools`
  const dialog = page.getByRole('dialog')
  const row = () => page.getByRole('listitem').filter({ hasText: label })
  const edit = () => row().getByRole('button', { name: `Edit pool: ${label}`, exact: true })
  const heading = page.getByRole('heading', { name: 'Capacity pools', exact: true })
  const button = (name, scope = page) => scope.getByRole('button', { name, exact: true })
  let idForEdits
  async function submit(name, status) {
    const response = page.waitForResponse((response) => (response.url() === api || response.url() === `${api}/${idForEdits}`) && response.request().method() === 'POST')
    await button(name, dialog).click()
    const result = await response
    assert.equal(result.status(), status)
    return result
  }
  await mkdir(visual, { recursive: true, mode: 0o700 })
  stage('Capacity pools: admin navigation, keyboard dialog, invalid cap and create')
  await page.getByRole('link', { name: 'Model services', exact: true }).press('Enter')
  await page.getByRole('link', { name: 'Capacity pools', exact: true }).click()
  await heading.waitFor()
  await page.getByText('No capacity pools yet.').waitFor()
  assert.equal(new URL(page.url()).pathname, route)
  await button('Create pool').press('Enter')
  await dialog.getByRole('textbox', { name: 'Pool name' }).fill(label)
  await dialog.getByRole('textbox', { name: 'Description (optional)' }).fill('Accelerators shared by two serving instances')
  const cap = dialog.getByRole('textbox', { name: 'Concurrency cap' })
  await cap.fill('0')
  await button('Create pool', dialog).press('Enter')
  await dialog.getByText('Enter a whole number from 1 to 2,147,483,647.').waitFor()
  assert.equal(await cap.evaluate((field) => document.activeElement === field), true)
  await cap.fill('3')
  await dialog.getByRole('radio', { name: 'Enabled', exact: true }).check()
  await checkA11y(page)
  await page.screenshot({ path: `${visual}/create-en-light.png` })
  await submit('Create pool', 201)
  await dialog.waitFor({ state: 'hidden' })
  await page.locator('.workbench-toast').getByText('Capacity pool created.').waitFor()
  await row().getByText('Enabled', { exact: true }).waitFor()
  // Read through the current-authority list instead of depending on CDP retaining a POST response body.
  const csrf = (await (await page.request.get(`${origin}/api/identity/account`)).json()).session.csrf
  const list = await page.request.post(`${api}/list`, { data: { after_name: '', after_id: '' }, headers: {
    Origin: origin, 'X-KSRAG-Request': 'identity', 'X-KSRAG-CSRF': csrf,
  } })
  assert.equal(list.status(), 200)
  const { id } = (await list.json()).pools.find((pool) => pool.name === label)
  idForEdits = id

  const poolList = page.getByRole('list', { name: 'Capacity pools', exact: true })
  async function checkBoundedList() {
    // Panel resizing and container queries settle on the browser's layout frame.
    await page.waitForFunction(([list, action]) => Math.abs(list.getBoundingClientRect().right - action.getBoundingClientRect().right) <= 2,
      [await poolList.elementHandle(), await edit().elementHandle()])
    const pane = await page.getByRole('main').boundingBox()
    const list = await poolList.boundingBox()
    const create = await button('Create pool').boundingBox()
    const action = await edit().boundingBox()
    assert.ok(pane.width - list.width >= 160, 'Wide workspace must not stretch a short registry list')
    assert.ok(Math.abs((list.x + list.width) - (create.x + create.width)) <= 2, 'Create aligns to the list')
    assert.ok(Math.abs((list.x + list.width) - (action.x + action.width)) <= 2, 'Edit stays with its row')
    return list.width
  }
  stage('Capacity pools: bounded list and aligned actions at wide desktop sizes')
  await page.screenshot({ path: `${visual}/list-en-light-width-1440.png` })
  const desktopListWidth = await checkBoundedList()
  await page.setViewportSize({ width: 1920, height: 1080 })
  assert.equal(await checkBoundedList(), desktopListWidth)
  await page.screenshot({ path: `${visual}/list-en-light-wide.png` })
  await page.setViewportSize({ width: 1440, height: 900 })

  stage('Capacity pools: Workbench controls and draft discard/focus return')
  const workbench = page.getByRole('main')
  const before = await workbench.boundingBox()
  const separator = page.getByRole('separator', { name: 'Resize navigation' })
  const bar = await separator.boundingBox()
  await page.mouse.move(bar.x + bar.width / 2, bar.y + bar.height / 2)
  await page.mouse.down()
  await page.mouse.move(bar.x + 100, bar.y + bar.height / 2, { steps: 6 })
  await page.mouse.up()
  assert.ok((await workbench.boundingBox()).width < before.width)
  await separator.press('ArrowLeft')
  assert.ok((await workbench.boundingBox()).width > before.width - 100)
  await button('Hide navigation', page.locator('.topbar')).click()
  const expanded = (await workbench.boundingBox()).width
  assert.ok(expanded > before.width)
  await button('Show navigation', page.locator('.topbar')).click()
  assert.ok((await workbench.boundingBox()).width < expanded)
  await button('Maximize workspace').click()
  assert.equal((await workbench.boundingBox()).width, expanded)
  assert.equal(await checkBoundedList(), desktopListWidth)
  await button('Restore layout').click()
  await button('Layout').click()
  await page.getByRole('menuitem', { name: 'Reset panel layout' }).click()
  await edit().press('Enter')
  await dialog.getByText(id, { exact: true }).waitFor()
  await cap.fill('8')
  await cap.press('Escape')
  await dialog.getByText('Discard the unsaved changes to this pool?').waitFor()
  await button('Stay here', dialog).click()
  assert.equal(await cap.inputValue(), '8')
  await button('Cancel', dialog).click()
  await button('Discard changes', dialog).click()
  await dialog.waitFor({ state: 'hidden' })
  await page.waitForFunction(() => document.activeElement?.getAttribute('aria-label')?.startsWith('Edit pool:'))
  await row().getByText('3', { exact: true }).waitFor()

  stage('Capacity pools: separate editor becomes stale after committed disable')
  const second = await context.newPage()
  try {
    await second.goto(`${origin}${route}`)
    const otherDialog = second.getByRole('dialog')
    await second.getByRole('button', { name: `Edit pool: ${label}`, exact: true }).click()
    await otherDialog.getByRole('textbox', { name: 'Concurrency cap' }).fill('9')
    await page.bringToFront()
    await edit().click()
    await dialog.getByRole('radio', { name: 'Disabled', exact: true }).check()
    await cap.fill('2')
    await submit('Save pool', 204)
    await row().getByText('Disabled', { exact: true }).waitFor()
    await row().getByText('2', { exact: true }).waitFor()
    const response = second.waitForResponse((r) => r.url() === `${api}/${id}` && r.request().method() === 'POST')
    await button('Save pool', otherDialog).click()
    assert.equal((await response).status(), 409)
    await otherDialog.getByRole('alert').getByText(/Your edits were not saved/).waitFor()
    assert.equal(await otherDialog.getByRole('textbox', { name: 'Concurrency cap' }).inputValue(), '9')
    assert.equal(await otherDialog.getByRole('button', { name: 'Save pool' }).count(), 0)
    await button('Close and refresh', otherDialog).click()
    await second.getByRole('listitem').filter({ hasText: label }).getByText('2', { exact: true }).waitFor()
  } finally { await second.close() }
  await page.bringToFront()
  await page.reload()
  await row().getByText('Disabled', { exact: true }).waitFor()
  await edit().click()
  await dialog.getByText(id, { exact: true }).waitFor()
  await dialog.getByRole('radio', { name: 'Enabled', exact: true }).check()
  await submit('Save pool', 204)
  await row().getByText('Enabled', { exact: true }).waitFor()
  await checkA11y(page)
  await page.screenshot({ path: `${visual}/list-en-light.png` })

  stage('Capacity pools: Russian dark narrow layout and browser zoom')
  await page.goto(`${origin}/account/preferences`)
  await choose(page, 'Appearance', 'Dark')
  await choose(page, 'Language', 'Русский')
  await page.getByRole('link', { name: 'Модельные сервисы', exact: true }).click()
  await page.getByRole('link', { name: 'Пулы ресурсов', exact: true }).click()
  await page.setViewportSize({ width: 390, height: 844 })
  await row().getByText('Включён', { exact: true }).waitFor()
  const mobileList = await page.getByRole('list', { name: 'Пулы ресурсов', exact: true }).boundingBox()
  const mobilePane = await workbench.boundingBox()
  assert.ok(mobilePane.width - mobileList.width <= 24, 'Narrow list uses the available width inside its gutters')
  await checkLayout(page)
  await checkA11y(page)
  await page.screenshot({ path: `${visual}/list-ru-dark-narrow.png` })
  await row().getByRole('button', { name: `Изменить пул: ${label}`, exact: true }).click()
  await dialog.getByText(id, { exact: true }).waitFor()
  await checkLayout(page)
  await checkA11y(page)
  await page.screenshot({ path: `${visual}/edit-ru-dark-narrow.png` })
  await button('Отмена', dialog).click()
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
  await page.screenshot({ path: `${visual}/list-ru-dark-zoom200.png` })
  await zoom(1)

  stage('Capacity pools: ordinary signed-in browser cannot navigate or read')
  const guest = await context.newPage()
  try {
    const { proof, password } = await fixture('invite-ordinary')
    await page.locator('.account-trigger').click()
    await page.getByRole('menuitem', { name: 'Выйти', exact: true }).click()
    await page.getByRole('heading', { name: 'Вход', exact: true }).waitFor()
    await guest.goto(`${origin}/register#proof=${proof}`)
    await guest.locator('input[name=username]').fill('review-member-01')
    await guest.locator('input[name=password]').fill(password)
    await guest.locator('input[name=confirm]').fill(password)
    const registered = guest.waitForResponse((r) => r.url() === `${origin}/api/identity/register` && r.status() === 204)
    await guest.locator('button[type=submit]').click()
    await registered
    await guest.goto(`${origin}/sign-in`)
    await guest.locator('input[name=username]').fill('review-member-01')
    await guest.locator('input[name=password]').fill(password)
    await guest.locator('button[type=submit]').click()
    await guest.getByRole('heading', { name: 'Моя учётная запись' }).waitFor()
    await guest.goto(`${origin}${route}`)
    await guest.getByRole('alert').getByText('Настройка пулов ресурсов доступна только администраторам.').waitFor()
    assert.equal(await guest.getByRole('link', { name: 'Модельные сервисы' }).count(), 0)
    const csrf = (await (await guest.request.get(`${origin}/api/identity/account`)).json()).session.csrf
    assert.equal((await guest.request.post(`${api}/list`, { data: { after_name: '', after_id: '' }, headers: {
      Origin: origin, 'X-KSRAG-Request': 'identity', 'X-KSRAG-CSRF': csrf,
    } })).status(), 403)
  } finally { await guest.close() }
  console.error('PASS capacity pools: real admin create/edit/disable/re-enable, stale draft, layout, EN/RU, themes, zoom, axe and ordinary denial')
}
