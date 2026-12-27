import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import { choose } from './controls.mjs'

const output = '.runtime/s04-r2/visual'
const connections = '/admin/model-services/endpoints'
const login = 'spatial-member-04'

export async function verifyR2Exemplars({ page, context, origin, detailRoute, name, viewports, fixture, stage, checkLayout, checkA11y }) {
  await mkdir(output, { recursive: true, mode: 0o700 })
  const shot = file => page.screenshot({ path: `${output}/${file}.png` })
  const button = name => page.getByRole('button', { name, exact: true })
  const nav = async (label, locale) => {
    const primary = page.getByRole('navigation', { name: locale === 'ru' ? 'Основная навигация' : 'Primary navigation' })
    if (!await primary.isVisible()) await button(locale === 'ru' ? 'Показать навигацию' : 'Show navigation').click()
    await primary.getByRole('link', { name: label, exact: true }).click()
  }
  const preferences = async (before, mode, language) => {
    await page.locator('.account-trigger').click()
    await page.getByRole('menuitem', { name: before === 'ru' ? 'Настройки интерфейса' : 'Preferences', exact: true }).click()
    if (before !== language) await choose(page, before === 'ru' ? 'Язык' : 'Language', language === 'ru' ? 'Русский' : 'English')
    await choose(page, language === 'ru' ? 'Оформление' : 'Appearance', language === 'ru' ? (mode === 'dark' ? 'Тёмное' : 'Светлое') : (mode === 'dark' ? 'Dark' : 'Light'))
    await page.waitForFunction(([locale, scheme]) => document.documentElement.lang === locale && document.documentElement.dataset.mantineColorScheme === scheme, [language, mode])
  }
  stage('R2 Users: real filtering, paging, confirmed command, and drawer focus')
  assert.equal((await fixture('seed-workbench-users')).added, 26)
  await page.goto(`${origin}/admin/users`)
  const filter = page.getByRole('textbox', { name: 'Find users' })
  await filter.fill('spatial-member-')
  await filter.press('Enter')
  await page.getByRole('link', { name: login, exact: true }).waitFor()
  await button('Next page').click()
  await page.getByRole('link', { name: 'spatial-member-26', exact: true }).waitFor()
  await button('Previous page').click()
  const row = page.getByRole('link', { name: login, exact: true })
  await row.waitFor()
  await row.press('Enter')
  const drawer = page.getByRole('dialog', { name: 'User details' })
  await drawer.getByRole('heading', { name: login }).waitFor()
  await checkA11y(page)
  await shot('users-drawer-en-light-1440')
  await page.keyboard.press('Escape')
  await drawer.waitFor({ state: 'hidden' })
  await page.waitForFunction(value => document.activeElement?.matches(".user-link") && document.activeElement?.querySelector("strong")?.textContent === value, login)
  assert.equal(await filter.inputValue(), 'spatial-member-')
  const target = page.getByRole('link', { name: 'spatial-member-05', exact: true })
  await target.click({ button: 'right' })
  const disable = page.getByRole('menuitem', { name: 'Disable account' })
  await disable.press('Enter')
  const confirmation = page.getByRole('dialog', { name: 'Disable account' })
  await confirmation.getByText('spatial-member-05', { exact: true }).waitFor()
  await confirmation.getByRole('button', { name: 'Cancel' }).click()
  await button('Actions for spatial-member-05').press('Enter')
  await disable.press('Enter')
  const command = page.waitForResponse(response => /\/api\/identity\/admin\/users\/[0-9a-f-]+$/.test(response.url()) && response.request().method() === 'POST')
  await confirmation.getByRole('button', { name: 'Disable account' }).click()
  assert.equal((await command).status(), 204)
  await confirmation.waitFor({ state: 'hidden' })
  await page.getByRole('row').filter({ has: target }).getByText('Disabled', { exact: true }).filter({ visible: true }).waitFor()
  await shot('users-directory-en-light-1440')
  await filter.fill('not-an-existing-r2-account'); await filter.press('Enter')
  await page.getByText('No users match these filters.').waitFor()
  await button('Clear filters').click()
  assert.equal(await filter.inputValue(), '')

  stage('R2 shell: spatial controls, bounded layout, retained context')
  const separator = page.getByRole('separator')
  const workspace = page.getByRole('main')
  const original = (await workspace.boundingBox()).width
  await separator.press('ArrowRight')
  await page.waitForFunction(start => document.querySelector('#task').getBoundingClientRect().width !== start, original)
  const resized = (await workspace.boundingBox()).width
  const grip = await separator.boundingBox()
  await page.mouse.move(grip.x + grip.width / 2, grip.y + 100)
  await page.mouse.down(); await page.mouse.move(grip.x + 28, grip.y + 100, { steps: 4 }); await page.mouse.up()
  await page.waitForFunction(start => document.querySelector('#task').getBoundingClientRect().width !== start, resized)
  await button('Hide navigation').press('Enter')
  assert.ok((await workspace.boundingBox()).width > resized)
  await page.reload()
  await button('Show navigation').waitFor()
  await button('Show navigation').press('Enter')
  await separator.waitFor({ state: 'attached' })
  await button('Layout').press('Enter')
  await page.getByRole('menuitem', { name: 'Reset panel layout' }).press('Enter')
  await page.waitForFunction(start => Math.abs(document.querySelector('#task').getBoundingClientRect().width - start) < 2, original)

  stage('R2 connections: follow record, return to its trigger, secondary settings')
  await page.goto(`${origin}${connections}`)
  const link = page.getByRole('link', { name, exact: true })
  const list = page.getByRole('region', { name: 'Connections', exact: true })
  await link.waitFor()
  assert.equal(await list.getByRole('link').count(), 1)
  assert.equal(await list.getByRole('link', { name: /details/i }).count(), 0)
  await button('Add connection').focus()
  await page.keyboard.press('Tab')
  assert.ok(await link.evaluate(el => el === document.activeElement && el.matches(':focus-visible')))
  await shot('connections-keyboard-en-light-1440')
  await page.keyboard.press('Enter')
  const heading = page.getByRole('heading', { name, exact: true })
  await heading.waitFor()
  assert.ok(await heading.evaluate(el => el === document.activeElement))
  await page.getByText('Connection details and limits').click()
  assert.ok(await page.locator('details[open]').getByText(/transport deadline/i).first().isVisible())
  await shot('connection-detail-en-light-1440')
  await page.getByRole('link', { name: 'Back to connections' }).press('Enter')
  await link.waitFor()
  assert.ok(await link.evaluate(el => el === document.activeElement))
  // Clicking the far end of the entry uses the same native link as its name.
  const box = await link.boundingBox()
  await link.click({ position: { x: box.width - 12, y: box.height / 2 } })
  await heading.waitFor()
  await page.goBack()
  await link.waitFor()
  assert.ok(await link.evaluate(el => el === document.activeElement))
  stage('R2 connections: register a configured model without a runtime send')
  await link.click()
  await button('Add model by exact ID').click()
  const modelForm = page.getByRole('dialog')
  await modelForm.getByRole('textbox', { name: 'Exact provider model ID' }).fill('Synthetic/Chat:Exact')
  await modelForm.getByRole('textbox', { name: 'Model display name' }).fill('Synthetic Chat')
  await choose(page, 'Installed adapter', 'OpenAI Chat Completions · v1')
  const saved = page.waitForResponse(response => response.url().endsWith('/config/register') && response.request().method() === 'POST')
  await modelForm.getByRole('button', { name: 'Add model', exact: true }).click()
  assert.equal((await saved).status(), 201)
  const registered = page.getByRole('region', { name: 'Registered models' })
  await registered.getByText('Synthetic Chat', { exact: true }).waitFor()
  await registered.getByText('Configured', { exact: true }).waitFor()
  await registered.getByRole('button', { name: /^Edit settings for Synthetic Chat/ }).press('Enter')
  await modelForm.waitFor()
  await modelForm.getByRole('button', { name: 'Cancel' }).click()
  await checkA11y(page)
  await shot('connection-detail-with-model-en-light-1440')

  let locale = 'en'
  for (const [language, theme, widths] of [
    ['en', 'light', viewports], ['en', 'dark', [[1440, 900]]],
    ['ru', 'light', [[1440, 900]]], ['ru', 'dark', viewports],
  ]) {
    stage(`R2 viewport matrix: ${language}-${theme}`)
    await preferences(locale, theme, language)
    locale = language
    for (const usersScreen of [true, false]) {
      await nav(usersScreen ? (locale === 'ru' ? 'Пользователи' : 'Users') : (locale === 'ru' ? 'Модельные сервисы' : 'Model services'), locale)
      if (!usersScreen && new URL(page.url()).search) await page.getByRole('link', { name: locale === 'ru' ? 'К списку подключений' : 'Back to connections' }).click()
      if (usersScreen) {
        await page.getByRole('heading', { name: locale === 'ru' ? 'Пользователи' : 'Users', exact: true }).waitFor()
        await page.locator('.users-table table').waitFor()
      } else await link.waitFor()
      for (const [width, height] of widths) {
        await page.setViewportSize({ width, height })
        await checkLayout(page)
        assert.ok(await page.locator('.admin-workspace:visible').evaluate(el => el.scrollWidth <= el.clientWidth + 1))
        const directory = await page.locator('.data-surface:visible').boundingBox()
        assert.ok(directory.width <= 1101)
        if ([1440, 390].includes(width)) {
          await checkA11y(page)
          await shot(`${usersScreen ? 'users' : 'connections'}-${locale}-${theme}-${width}`)
        }
      }
    }
  }
  await page.setViewportSize({ width: 1440, height: 900 })
  assert.equal(new URL(await link.getAttribute('href'), origin).pathname + new URL(await link.getAttribute('href'), origin).search, detailRoute)
  await link.click()
  await page.getByRole('heading', { name, exact: true }).waitFor()
  await checkA11y(page)
  await shot('connection-detail-ru-dark-1440')
  const worker = context.serviceWorkers()[0] ?? await context.waitForEvent('serviceworker')
  const zoom = (factor) => worker.evaluate(async value => {
    const [tab] = await chrome.tabs.query({ active: true })
    await chrome.tabs.setZoom(tab.id, value)
    return chrome.tabs.getZoom(tab.id)
  }, factor)
  assert.equal(await zoom(2), 2)
  try {
    await page.waitForFunction(() => devicePixelRatio === 2 && innerWidth === 720)
    await checkLayout(page)
    await checkA11y(page)
    await shot('connection-detail-ru-dark-zoom200')
    await button('Показать навигацию').press('Enter')
    await page.getByRole('dialog', { name: 'Основная навигация' }).getByRole('link', { name: 'Пользователи', exact: true }).press('Enter')
    await page.getByRole('heading', { name: 'Пользователи', exact: true }).waitFor()
    await page.waitForFunction(() => document.activeElement?.textContent?.trim() === 'Пользователи')
    await checkLayout(page)
  } finally { assert.equal(await zoom(1), 1) }
  await preferences('ru', 'light', 'en')
  console.error('PASS R2: real representative screens, spatial controls, target-specific actions, all viewport/theme/locale checks and Chromium 200% zoom')
}
