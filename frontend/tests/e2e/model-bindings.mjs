import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import { choose } from './controls.mjs'

const visual = '.runtime/s043-pools-visual'
const base = '/admin/model-services'
const route = `${base}/models`
const proxy = 'Synthetic proxy endpoint'
const poolA = 'Synthetic accelerator A'
const poolB = 'Synthetic accelerator B'
const chat = 'Synthetic chat A'
const alias = 'Synthetic chat alias on A'
const modelB = 'Synthetic model B'
const btn = (area, name) => area.getByRole('button', { name, exact: true })
const detailButton = (area, name) => btn(area, `View details: ${name}`)
const editButton = (area, name) => btn(area, `Edit settings: ${name}`)
async function chooseReference(page, label, name, supportingText) {
  const field = page.getByRole('combobox', { name: label, exact: true })
  await field.click()
  const option = page.getByRole('option').filter({ hasText: `${name} · ${supportingText}` })
  const text = await option.textContent()
  assert.match(text, /[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/)
  await option.click()
  assert.equal(await field.inputValue(), text)
  return text.split(' · ').at(-1)
}


export async function verifyModels({ origin, page, context, checkLayout, checkA11y, stage, fixture }) {
  const dialog = page.getByRole('dialog')
  const textbox = (name) => dialog.getByRole('textbox', { name, exact: true })
  const detail = page.locator('#models-inspector')
  const list = (name) => page.getByRole('list', { name, exact: true })
  const capture = (name) => page.screenshot({ path: `${visual}/${name}.png` })
  const allowedOrigin = new URL(origin).origin
  await context.route((url) => ['http:', 'https:'].includes(url.protocol) && url.origin !== allowedOrigin, (request) => {
    throw new Error('Unexpected non-preview request in synthetic Model services journey')
  })
  await mkdir(visual, { recursive: true, mode: 0o700 })
  stage('S04.3: set up two synthetic pools and one keyless proxy')
  await page.getByRole('link', { name: 'Model services', exact: true }).click()
  for (const [name, cap] of [[poolA, '2'], [poolB, '1']]) {
    await btn(page, 'Create pool').click()
    await textbox('Pool name').fill(name)
    await textbox('Concurrency cap').fill(cap)
    await dialog.getByRole('radio', { name: 'Enabled', exact: true }).check()
    await btn(dialog, 'Create pool').click()
    await btn(page, `View pool: ${name}`).waitFor()
  }
  await page.getByRole('link', { name: 'Endpoints', exact: true }).click()
  await btn(page, 'Create endpoint').click()
  await textbox('Endpoint name').fill(proxy)
  await textbox('Connection base URL').fill('http://proxy.invalid/tenant/api/v1')
  await choose(page, 'Declared trust', 'Local route')
  await choose(page, 'Authentication', 'No key (explicit)')
  await textbox('Concurrency cap').fill('7')
  assert.equal(await dialog.getByText('Operation', { exact: true }).count(), 0)
  await btn(dialog, 'Create endpoint').click()
  await btn(page, `View endpoint: ${proxy}`).click()
  const endpointInspector = page.locator('#endpoint-inspector')
  await endpointInspector.getByText('http://proxy.invalid/tenant/api/v1', { exact: true }).waitFor()
  const endpointId = await endpointInspector.locator('code').textContent()
  await capture('reference-endpoint-1440')

  stage('S04.3: endpoint-first add model, default settings, and atomic Chat save')
  await btn(page.locator('#endpoint-inspector'), 'Add model').click()
  const endpointField = dialog.getByRole('combobox', { name: 'Endpoint', exact: true })
  assert.match(await endpointField.inputValue(), /Synthetic proxy endpoint/)
  assert.equal(await textbox('Embedding model version').count(), 0)
  assert.equal(await dialog.getByRole('combobox', { name: 'Additional capacity pool' }).count(), 0)
  await textbox('Exact provider model ID').fill('Proxy/Chat-Q4:Exact')
  await textbox('Model display name').fill(chat)
  assert.equal(await dialog.getByRole('combobox', { name: 'Installed adapter' }).inputValue(), '')
  await choose(page, 'Installed adapter', 'OpenAI Chat Completions · v1')
  await dialog.getByText('chat/completions', { exact: true }).waitFor()
  await dialog.getByRole('checkbox', { name: 'Declare vision input' }).check()
  await dialog.getByRole('checkbox', { name: 'Declare tool calling' }).check()
  await textbox('Context limit (tokens)').fill('8192')
  await checkA11y(page)
  await capture('chat-registration-1440')
  const chatSaved = page.waitForResponse((response) => response.url().endsWith('/config/register') && response.request().method() === 'POST')
  await btn(dialog, 'Add model').click()
  const chatReceipt = await chatSaved
  assert.equal(chatReceipt.status(), 201)
  const savedChat = chatReceipt.request().postDataJSON()
  assert.equal(savedChat.endpoint_id, endpointId)
  assert.equal(savedChat.adapter_id, 'openai-compatible-chat-completions')
  assert.equal(savedChat.path, 'chat/completions')
  assert.equal(savedChat.pool_id, '')
  assert.equal(savedChat.model_revision, null)
  await dialog.waitFor({ state: 'hidden' })
  await detail.getByText('Proxy/Chat-Q4:Exact', { exact: true }).waitFor()
  await detail.getByText('Endpoint concurrency cap', { exact: true }).waitFor()
  await detail.getByText('Inherit endpoint capacity only', { exact: true }).waitFor()
  assert.equal(await detail.getByText('Declared · Not verified', { exact: true }).count(), 2)
  assert.equal(await page.getByRole('button', { name: /^(Test|Discover|Serving deployments)$/ }).count(), 0)
  await capture('model-and-chat-companion-1440')

  await detailButton(page, chat).waitFor()
  const chooseEndpoint = () => chooseReference(page, 'Endpoint', proxy, 'http://proxy.invalid/tenant/api/v1')
  async function pickPool(name, cap) {
    await btn(dialog, 'Advanced capacity').click()
    return chooseReference(page, 'Additional capacity pool', name, `Cap ${cap}`)
  }
  async function register(exactId, expectedName, pool, cap, previouslyRegistered) {
    await btn(page, 'Add model').click()
    assert.equal(await textbox('Exact provider model ID').count(), 0)
    await capture('pick-endpoint-first')
    await chooseEndpoint()
    await textbox('Exact provider model ID').fill(exactId)
    if (expectedName !== exactId) await textbox('Model display name').fill(expectedName)
    await choose(page, 'Installed adapter', 'OpenAI Chat Completions · v1')
    const poolId = await pickPool(pool, cap)
    const saved = page.waitForResponse((response) => response.url().endsWith('/config/register') && response.request().method() === 'POST')
    await btn(dialog, 'Add model').click()
    const receipt = await saved
    assert.equal(receipt.status(), 201)
    assert.equal(receipt.request().postDataJSON().pool_id, poolId)
    await dialog.waitFor({ state: 'hidden' })
    await detail.getByRole('heading', { name: expectedName, exact: true }).waitFor()
    await detail.getByText(pool, { exact: true }).waitFor()
    await detailButton(page, expectedName).waitFor()
    for (const name of previouslyRegistered) await detailButton(page, name).waitFor({ timeout: 5000 })
    return poolId
  }
  stage('S04.3: optional additional pools and alias sharing')
  const inheritedAlias = await register('Proxy/Alias', alias, poolA, 2, [chat])
  const poolBId = await register(modelB, modelB, poolB, 1, [chat, alias])
  assert.notEqual(inheritedAlias, poolBId)
  await capture('models-after-register-1440')
  await detailButton(page, chat).click()
  await detail.getByRole('heading', { name: chat, exact: true }).waitFor()
  await btn(detail, `Edit Chat binding: ${proxy}`).click()
  const sharedPool = await pickPool(poolA, 2)
  assert.equal(sharedPool, inheritedAlias)
  await btn(dialog, 'Save settings').click()
  await dialog.waitFor({ state: 'hidden' })
  await detail.getByText(poolA, { exact: true }).waitFor()

  async function add(name, operation, settings) {
    stage(`S04.3: save and inspect ${operation} binding`)
    await detailButton(page, name).click()
    await detail.getByRole('heading', { name, exact: true }).waitFor()
    await btn(detail, 'Add binding').click()
    const endpoint = dialog.getByRole('combobox', { name: 'Endpoint', exact: true })
    if (!(await endpoint.inputValue())) await chooseEndpoint()
    await choose(page, 'Operation', operation)
    if (operation === 'Dense embeddings') assert.equal(await dialog.getByRole('combobox', { name: 'Installed adapter' }).inputValue(), 'OpenAI Embeddings · v1')
    await settings?.()
    const save = page.waitForResponse((response) => response.url().endsWith('/bindings') && response.request().method() === 'POST')
    await btn(dialog, 'Add binding').click()
    const receipt = await save
    assert.equal(receipt.status(), 201)
    if (operation === 'Dense embeddings') assert.equal(receipt.request().postDataJSON().adapter_id, 'openai-compatible-embeddings')
    await dialog.waitFor({ state: 'hidden' })
    await detail.getByRole('article', { name: `${operation} · ${proxy}`, exact: true }).waitFor()
  }
  await add(chat, 'Dense embeddings', async () => {
    await textbox('Vector dimensions').fill('384')
    await textbox('Preprocessing identity').fill('plain@1')
    await choose(page, 'Distance metric', 'Cosine')
    await choose(page, 'Normalization', 'Unit length')
    await textbox('Query prefix').fill('query: ')
    await textbox('Document prefix').fill('passage: ')
  })
  await detail.getByText(/Embedding model version is unknown/).waitFor()
  await editButton(page, chat).click()
  await textbox('Embedding model version').fill('checkpoint-7')
  await btn(dialog, 'Save settings').click()
  await dialog.waitFor({ state: 'hidden' })
  await detail.getByText('checkpoint-7', { exact: true }).waitFor()
  await add(chat, 'Reranking', async () => { await textbox('Maximum tokens per document').fill('512') })
  await add(modelB, 'Learned sparse embeddings', async () => {
    await textbox('Vocabulary and weight encoding ID').fill('toy@2')
    await textbox('Preprocessing identity').fill('plain@1')
    await textbox('Vocabulary size').fill('1000')
    await textbox('Query prompt name').fill('Query')
  })
  await detail.getByText('toy@2', { exact: true }).waitFor()
  await btn(detail, 'Hide details').click()

  stage('S04.3: companion keyboard geometry, hide/restore, maximized layout and focus')
  await detailButton(page, chat).press('Enter')
  await detail.getByText('Proxy/Chat-Q4:Exact', { exact: true }).waitFor()
  assert.ok(await detail.evaluate((section) => section === document.activeElement))
  const size = (await detail.boundingBox()).width
  const separator = page.getByRole('separator', { name: 'Resize details' })
  await separator.press('ArrowLeft')
  await page.waitForFunction((before) => document.querySelector('#models-inspector').getBoundingClientRect().width !== before, size)
  await btn(detail, 'Hide details').press('Enter')
  await detail.waitFor({ state: 'hidden' })
  await page.waitForFunction((name) => document.activeElement?.getAttribute('aria-label') === `View details: ${name}`, chat)
  await btn(page, 'Show details').press('Enter')
  await detail.getByText('Proxy/Chat-Q4:Exact', { exact: true }).waitFor()
  await checkLayout(page)
  await checkA11y(page)
  await page.setViewportSize({ width: 1920, height: 1080 })
  await btn(page, 'Maximize workspace').click()
  await detail.waitFor({ state: 'hidden' })
  const bounds = await list('Registered models').boundingBox()
  const action = await editButton(page, chat).boundingBox()
  const create = await btn(page, 'Add model').boundingBox()
  assert.ok(Math.abs((bounds.x + bounds.width) - (action.x + action.width)) <= 2)
  assert.ok(Math.abs((bounds.x + bounds.width) - (create.x + create.width)) <= 2)
  await capture('models-wide-maximized')
  await btn(page, 'Show details').click()
  await detail.getByText('Proxy/Chat-Q4:Exact', { exact: true }).waitFor()
  await capture('models-wide-companion')

  const grip = await separator.boundingBox()
  const beforeDrag = (await detail.boundingBox()).width
  await page.mouse.move(grip.x + grip.width / 2, grip.y + grip.height / 2)
  await page.mouse.down()
  await page.mouse.move(grip.x - 55, grip.y + grip.height / 2, { steps: 6 })
  await page.mouse.up()
  await page.waitForFunction((before) => document.querySelector('#models-inspector').getBoundingClientRect().width > before + 20, beforeDrag)
  const savedWidth = Math.round((await detail.boundingBox()).width)
  await page.reload()
  await detailButton(page, chat).click()
  await page.waitForFunction((width) => Math.abs(document.querySelector('#models-inspector').getBoundingClientRect().width - width) <= 1, savedWidth)
  await separator.press('Enter')
  await page.waitForFunction(() => Math.abs(document.querySelector('#models-inspector').getBoundingClientRect().width - 360) <= 1)
  await page.evaluate(() => localStorage.setItem('ks-workbench:models-detail', '{"version":1,"width":99999,"open":true}'))
  await page.reload()
  await detailButton(page, chat).click()
  await page.waitForFunction(() => Math.abs(document.querySelector('#models-inspector').getBoundingClientRect().width - 600) <= 1)
  await separator.press('Enter')

  stage('S04.3: stale two-tab binding edit and discard with returned focus')
  const second = await context.newPage()
  try {
    await second.goto(`${origin}${route}`)
    await detailButton(second, chat).click()
    const edit = `Edit Chat binding: ${proxy}`
    await btn(second, edit).click()
    await btn(page, edit).click()
    await page.getByRole('dialog').getByRole('textbox', { name: 'Maximum output tokens' }).fill('900')
    await second.getByRole('dialog').getByRole('textbox', { name: 'Maximum output tokens' }).fill('901')
    await btn(dialog, 'Save settings').click()
    await dialog.waitFor({ state: 'hidden' })
    await btn(second.getByRole('dialog'), 'Save settings').click()
    const stale = second.getByRole('dialog').getByRole('alert').filter({ hasText: 'This configuration changed' })
    const refresh = btn(second.getByRole('dialog'), 'Close and refresh')
    const refreshButton = await refresh.elementHandle()
    await second.waitForFunction(([notice, button]) => {
      const message = notice.getBoundingClientRect()
      const action = button.getBoundingClientRect()
      return !notice.closest('.endpoint-form-fields') && message.top >= 0
        && message.bottom <= action.top && action.bottom <= window.innerHeight
    }, [await stale.elementHandle(), refreshButton])
    await second.screenshot({ path: `${visual}/stale-edit.png` })
    await refresh.click()
    await second.locator('#models-inspector').getByText('900', { exact: true }).waitFor()
    await editButton(page, chat).click()
    await textbox('Model display name').fill('Unsaved model label')
    await btn(dialog, 'Cancel').click()
    await btn(dialog, 'Stay here').click()
    assert.equal(await textbox('Model display name').inputValue(), 'Unsaved model label')
    await btn(dialog, 'Cancel').click()
    await btn(dialog, 'Discard changes').click()
    await page.waitForFunction((name) => document.activeElement?.getAttribute('aria-label') === `Edit settings: ${name}`, chat)
  } finally { await second.close() }

  stage('S04.3: keyboard selection of an existing additional pool at 390px')
  await page.setViewportSize({ width: 390, height: 844 })
  await btn(detail, `Edit Chat binding: ${proxy}`).click()
  const capacity = dialog.getByRole('combobox', { name: 'Additional capacity pool', exact: true })
  const targetOption = page.getByRole('option', { name: `${poolB} · Cap 1 · ${poolBId}`, exact: true })
  await page.waitForFunction((field) => !field.disabled, await capacity.elementHandle())
  await capacity.press('ArrowDown')
  await targetOption.waitFor()
  for (let i = 0; i < 4 && !await targetOption.getAttribute('data-combobox-selected'); i++) await capacity.press('ArrowDown')
  assert.equal(await targetOption.getAttribute('data-combobox-selected'), 'true')
  await targetOption.scrollIntoViewIfNeeded()
  await checkLayout(page)
  await capture('pool-picker-390-keyboard')
  await capacity.press('Enter')
  const selectedSummary = dialog.locator('p.pool-reference').filter({ hasText: poolBId })
  await selectedSummary.getByText(poolBId, { exact: true }).waitFor()
  await selectedSummary.scrollIntoViewIfNeeded()
  await checkLayout(page)
  await capture('pool-picker-selected-390')
  await btn(dialog, 'Cancel').click()
  await btn(dialog, 'Discard changes').click()
  await dialog.waitFor({ state: 'hidden' })

  stage('S04.3: narrow Russian dark and Back to list')
  await page.goto(`${origin}/account/preferences`)
  await choose(page, 'Appearance', 'Dark')
  await choose(page, 'Language', 'Русский')
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(`${origin}${route}`)
  await btn(page, `Сведения: ${chat}`).click()
  await detail.getByText('Proxy/Chat-Q4:Exact', { exact: true }).waitFor()
  assert.equal(await list('Зарегистрированные модели').count(), 0)
  await checkLayout(page)
  await checkA11y(page)
  await capture('models-companion-390-ru-dark')
  await btn(detail, 'К списку').click()
  await btn(page, `Изменить настройки: ${chat}`).waitFor()
  await capture('models-list-390-ru-dark')
  await page.setViewportSize({ width: 1440, height: 900 })
  await btn(page, `Сведения: ${chat}`).click()
  await detail.getByRole('heading', { name: chat }).waitFor()
  await checkLayout(page)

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
  await btn(detail, 'К списку').waitFor()
  await checkLayout(page)
  await checkA11y(page)
  await capture('models-ru-dark-zoom200')
  await zoom(1)

  stage('S04.3: registering on page two preserves the list and off-page Details')
  const configPath = `${origin}/api/identity${base}/config`
  const adminCsrf = (await (await page.request.get(`${origin}/api/identity/account`)).json()).session.csrf
  const headers = { Origin: origin, 'X-KSRAG-Request': 'identity', 'X-KSRAG-CSRF': adminCsrf }
  for (let i = 1; i <= 20; i++) {
    const name = `Synthetic paging fixture ${i}`
    const receipt = await page.request.post(`${configPath}/register`, { headers,
      data: { ...savedChat, name, provider_model_id: name } })
    assert.equal(receipt.status(), 201)
  }
  await page.goto(`${origin}${route}`)
  const modelList = list('Зарегистрированные модели')
  const previous = btn(page, 'Предыдущая страница')
  const next = btn(page, 'Следующая страница')
  const addModel = 'Добавить модель'
  await next.click()
  await previous.click({ trial: true })
  const currentRows = modelList.getByRole('button', { name: /^Сведения: / })
  const before = await currentRows.evaluateAll((buttons) => buttons.map((button) => button.getAttribute('aria-label')))
  assert.equal(before.length, 3)
  await btn(page, addModel).click()
  await chooseReference(page, 'Эндпоинт', proxy, 'http://proxy.invalid/tenant/api/v1')
  const recent = 'Synthetic registration from page two'
  await textbox('Точный ID модели у провайдера').fill(recent)
  await choose(page, 'Установленный адаптер', 'OpenAI Chat Completions · v1')
  await btn(dialog, addModel).click()
  await dialog.waitFor({ state: 'hidden' })
  const recentDetail = detail.getByRole('heading', { name: recent, exact: true })
  await recentDetail.waitFor()
  await previous.click({ trial: true })
  assert.ok(await next.isDisabled())
  for (const label of before) await btn(modelList, label).waitFor()
  await page.setViewportSize({ width: 390, height: 844 })
  await btn(detail, 'К списку').click()
  for (const label of before) await btn(modelList, label).waitFor()
  await capture('models-after-register-back-390')
  await page.setViewportSize({ width: 1440, height: 900 })
  await btn(page, 'Показать подробности').click()
  const recentRow = btn(modelList, `Сведения: ${recent}`)
  if (await recentRow.count()) {
    await previous.click()
    await next.click({ trial: true })
  }
  assert.equal(await recentRow.count(), 0)
  await recentDetail.waitFor()

  stage('S04.3: an access denial clears the list and cancels an earlier read')
  await btn(detail, 'Добавить привязку').click({ trial: true })
  const listApi = `${configPath}/models/list`
  const captured = Promise.withResolvers()
  const release = Promise.withResolvers()
  const late = Promise.withResolvers()
  await page.route(listApi, async (intercepted) => {
    try {
      const response = await intercepted.fetch({ timeout: 5000 })
      captured.resolve(response.status())
      await release.promise
      await intercepted.fulfill({ response }).catch(() => {})
    } catch (error) { captured.reject(error) } finally { late.resolve() }
  }, { times: 1 })
  await page.route(/\/bindings\/list$/, async (intercepted) => {
    assert.equal(await captured.promise, 200)
    await intercepted.fulfill({ status: 403, json: { status: 'denied' } })
  }, { times: 1 })
  const [cancelled] = await Promise.all([
    page.waitForEvent('requestfailed', { predicate: (request) => request.url() === listApi }),
    (async () => {
      try {
        await btn(page, 'Обновить').click()
        await page.getByRole('alert').getByText('Настройка моделей доступна только администраторам.').waitFor()
      } finally { release.resolve() }
      await late.promise
    })(),
  ])
  assert.match(cancelled.failure().errorText, /ERR_ABORTED/)
  assert.equal(await modelList.count(), 0)

  stage('S04.3: ordinary-member UI and API denial')
  const invitation = await fixture('invite-ordinary')
  await page.locator('.account-trigger').click()
  await page.getByRole('menuitem', { name: 'Выйти', exact: true }).click()
  await page.getByRole('heading', { name: 'Вход', exact: true }).waitFor()
  await page.goto(`${origin}/register#proof=${invitation.proof}`)
  await page.locator('input[name=username]').fill('review-member-01')
  await page.locator('input[name=password]').fill(invitation.password)
  await page.locator('input[name=confirm]').fill(invitation.password)
  const registered = page.waitForResponse((r) => r.url() === `${origin}/api/identity/register` && r.status() === 204)
  await page.locator('button[type=submit]').click()
  await registered
  await page.goto(`${origin}/sign-in`)
  await page.locator('input[name=username]').fill('review-member-01')
  await page.locator('input[name=password]').fill(invitation.password)
  await page.locator('button[type=submit]').click()
  await page.getByRole('heading', { name: 'Моя учётная запись' }).waitFor()
  await page.goto(`${origin}${route}`)
  await page.getByRole('alert').getByText('Настройка моделей доступна только администраторам.').waitFor()
  assert.equal(await page.getByRole('link', { name: 'Модельные сервисы' }).count(), 0)
  const csrf = (await (await page.request.get(`${origin}/api/identity/account`)).json()).session.csrf
  assert.equal((await page.request.post(`${origin}/api/identity${base}/config/models/list`, { data: { after_id: '' }, headers: { Origin: origin,
    'X-KSRAG-Request': 'identity', 'X-KSRAG-CSRF': csrf } })).status(), 403)
  console.error('PASS Models: four operations, shared capacity, list retention after save, stale edit, Workbench companion, narrow RU dark, axe and ordinary denial')
}
