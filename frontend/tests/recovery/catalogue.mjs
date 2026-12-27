import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import axe from 'axe-core'
import { openFixture } from './fixture-driver.mjs'

const interactive = process.argv.includes('--review')
const { browser, page, errors } = await openFixture(interactive, './catalogue.tsx')
const output = '.runtime/s04-r2/catalogue'
try {
  await page.getByRole('heading', { name: 'Component catalogue' }).waitFor()
  if (interactive) await new Promise(resolve => browser.on('disconnected', resolve))
  else {
    await mkdir(output, { recursive: true, mode: 0o700 })
    const pick = async (label, option) => {
      await page.getByRole('combobox', { name: label }).click()
      await page.getByRole('option', { name: option, exact: true }).click()
    }
    const accessible = async () => {
      await page.evaluate(axe.source)
      assert.deepEqual(await page.evaluate(async () => (await axe.run({ runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21aa'] } })).violations.map(({ id, nodes }) => [id, nodes.map(node => node.target)])), [])
    }
    await accessible()
    await page.screenshot({ path: `${output}/en-light-1440.png` })
    const account = page.getByRole('button', { name: /Ava Chen achen/ })
    await account.press('Enter')
    await page.getByRole('dialog', { name: 'User details' }).waitFor()
    await page.keyboard.press('Escape')
    await page.waitForFunction(() => document.activeElement?.textContent?.includes('Ava Chen'))
    const menu = page.getByRole('button', { name: 'Actions for Ava Chen' })
    await menu.press('Enter')
    await page.getByRole('menuitem', { name: 'Open user details' }).waitFor()
    await page.keyboard.press('Escape')
    await page.waitForFunction(() => document.activeElement?.getAttribute("aria-label") === "Actions for Ava Chen")
    const second = page.getByRole('button', { name: 'Максим Власов mvlasov' })
    const secondMenu = page.getByRole('button', { name: 'Actions for Максим Власов' })
    const details = page.getByRole('dialog', { name: 'User details' })
    async function checkSecond() {
      await details.getByText('Максим Власов', { exact: true }).waitFor()
      await details.getByText('mvlasov', { exact: true }).waitFor()
      await details.getByText('Disabled', { exact: true }).waitFor()
      await page.keyboard.press('Escape')
      await details.waitFor({ state: 'hidden' })
    }
    await second.press('Enter'); await checkSecond()
    await page.waitForFunction(() => document.activeElement?.textContent?.includes('Максим Власов'))
    await secondMenu.press('Enter')
    await page.getByRole('menuitem', { name: 'Open user details' }).press('Enter')
    await checkSecond()
    await page.waitForFunction(() => document.activeElement?.getAttribute('aria-label') === 'Actions for Максим Власов')
    for (const [mode, state] of [['Loading', 'Loading users…'], ['Empty', 'No users match'], ['Error', 'Could not load user information']]) {
      await pick('Specimen state', mode)
      await page.getByText(state, { exact: false }).first().waitFor()
    }
    await pick('Specimen state', 'Populated')
    const add = page.getByRole('button', { name: 'Add connection', exact: true })
    await add.press('Enter')
    const modal = page.getByRole('dialog', { name: 'Add connection' })
    const name = modal.getByRole('textbox').first()
    assert.ok(await name.evaluate(el => el === document.activeElement))
    await modal.getByRole('button', { name: 'Save endpoint' }).press('Enter')
    assert.ok(await name.evaluate(el => el.matches('[aria-invalid=true]') && el === document.activeElement))
    await name.fill('Synthetic catalogue connection')
    await modal.getByRole('button', { name: 'Save endpoint' }).click()
    await page.locator('.workbench-toast').waitFor()
    assert.ok(await add.evaluate(el => el === document.activeElement))
    await pick('Appearance', 'Dark')
    await pick('Language', 'Русский')
    await page.setViewportSize({ width: 390, height: 844 })
    await page.getByRole('heading', { name: 'Каталог компонентов' }).waitFor()
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth && document.documentElement.dataset.mantineColorScheme === 'dark'))
    await page.getByRole('button', { name: 'Показать навигацию' }).press('Enter')
    await page.getByRole('dialog', { name: 'Основная навигация' }).waitFor()
    await page.keyboard.press('Escape')
    await page.getByRole('dialog', { name: 'Основная навигация' }).waitFor({ state: 'hidden' })
    assert.ok(await page.locator('.data-surface').first().evaluate(surface => {
      const sample = document.createElement('span')
      sample.style.color = 'var(--surface)'
      surface.append(sample)
      const expected = getComputedStyle(sample).color
      sample.remove()
      return getComputedStyle(surface).backgroundColor === expected
    }), 'The rendered dark surface uses the shared token')
    await accessible()
    await page.screenshot({ path: `${output}/ru-dark-390.png` })
    assert.deepEqual(errors, [])
    console.log('PASS production component catalogue: state transitions, keyboard menus/dialogs, feedback, narrow navigation, locale, theme and axe')
  }
} finally { await browser.close() }
