import assert from 'node:assert/strict'

// Exercise the real themed popup, not the underlying data attribute.
export async function choose(page, label, option) {
  const field = page.getByRole('combobox', { name: label, exact: true })
  await field.click()
  await page.getByRole('option', { name: option, exact: true }).click()
  // The accessible name of the language control changes with the locale.
  const selected = label === 'Language' || label === 'Язык' ? page.locator('.language-select input') : field
  assert.equal(await selected.inputValue(), option)
}

export async function skipToEntry(page) {
  const skip = page.getByRole('link', { name: 'Skip to content' })
  await skip.press('Enter')
  assert.ok(await page.getByRole('main').evaluate((el) => el === document.activeElement))
  assert.equal(new URL(page.url()).hash, '')
}
