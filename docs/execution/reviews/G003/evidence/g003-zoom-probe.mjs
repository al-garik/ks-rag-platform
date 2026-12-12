import { chromium } from '/home/igor/.npm/_npx/9833c18b2d85bc59/node_modules/playwright/index.mjs'
import fs from 'node:fs'

const profile = fs.mkdtempSync('/home/igor/g003-zoom-tmp/profile-')
const outDir = '/tmp/g003-zoom-probe'
const context = await chromium.launchPersistentContext(profile, {
  executablePath: '/snap/bin/chromium',
  headless: false,
  ignoreDefaultArgs: ['--disable-extensions', '--disable-component-extensions-with-background-pages'],
  viewport: { width: 1440, height: 900 },
  args: [
    '--headless=new', '--no-sandbox',
    '--disable-extensions-except=/home/igor/g003-zoom-tmp/ext',
    '--load-extension=/home/igor/g003-zoom-tmp/ext',
    '--no-first-run',
    '--no-default-browser-check',
  ],
})
const results = { profile, steps: [] }
try {
  let [page] = context.pages()
  if (!page) page = await context.newPage()
  await page.goto('http://192.168.1.12:5173/showcase/collections', { waitUntil: 'networkidle' })
  let workers = context.serviceWorkers()
  if (workers.length === 0) {
    await context.waitForEvent('serviceworker', { timeout: 15000 }).catch(() => {})
    workers = context.serviceWorkers()
  }
  results.steps.push({ step: 'serviceWorkers', urls: workers.map(w => w.url()) })
  const sw = workers.find(w => w.url().endsWith('/sw.js'))
  if (!sw) throw new Error('extension service worker not available')
  const extId = new URL(sw.url()).host
  results.extId = extId

  const call = (cmd, factor) => page.evaluate(({ extId, cmd, factor }) => new Promise((resolve, reject) => {
    chrome.runtime.sendMessage(extId, { cmd, factor }, resp => {
      if (chrome.runtime.lastError) reject(new Error(chrome.runtime.lastError.message))
      else resolve(resp)
    })
  }), { extId, cmd, factor })

  const metrics = () => page.evaluate(() => ({
    innerWidth, innerHeight, devicePixelRatio, outerWidth,
    docScrollWidth: document.documentElement.scrollWidth,
    bodyFontPx: getComputedStyle(document.querySelector('.showcase') || document.body).fontSize,
    h1Rect: (() => { const el = document.querySelector('main h1'); if (!el) return null; const r = el.getBoundingClientRect(); return { w: Math.round(r.width), h: Math.round(r.height) } })(),
  }))

  results.steps.push({ step: 'baseline', zoom: await call('get'), metrics: await metrics() })
  await page.screenshot({ path: `${outDir}/reader-100.png` })

  const setResp = await call('set', 2)
  await page.waitForTimeout(600)
  results.steps.push({ step: 'setZoom2', resp: setResp, metrics: await metrics() })

  // reader at 200%
  await page.goto('http://192.168.1.12:5173/showcase/collections/collection-public-works/ku/ku-pw-documents/artifact/artifact-pw-maintenance-manual?collectionId=collection-public-works&sourceRevisionId=revision-pw-manual-2', { waitUntil: 'networkidle' }).catch(async () => {})
  results.steps.push({ step: 'readerUrl', url: page.url() })
  await page.waitForTimeout(400)
  results.steps.push({ step: 'readerZoom', zoom: await call('get'), metrics: await metrics() })
  await page.screenshot({ path: `${outDir}/reader-200.png`, fullPage: false })

  // keyboard tab check at 200%
  const tabCheck = await page.evaluate(() => !!document.querySelector('[role="tab"]'))
  results.steps.push({ step: 'readerHasTabs', tabCheck })
  if (tabCheck) {
    await page.locator('[role="tab"][aria-selected="true"]').focus()
    await page.keyboard.press('ArrowRight')
    results.steps.push({ step: 'readerTabRight', active: await page.evaluate(() => document.activeElement?.textContent), view: new URL(page.url()).searchParams.get('view') })
  }

  // navigation at 200%
  await page.goto('http://192.168.1.12:5173/showcase/collections', { waitUntil: 'networkidle' })
  await page.waitForTimeout(400)
  results.steps.push({ step: 'navZoom', zoom: await call('get'), metrics: await metrics() })
  await page.screenshot({ path: `${outDir}/collections-200.png` })
  const navVisible = await page.evaluate(() => {
    const links = [...document.querySelectorAll('nav a')].map(a => { const r = a.getBoundingClientRect(); return { text: a.textContent.trim(), right: Math.round(r.right), fits: r.right <= innerWidth } })
    return links
  })
  results.steps.push({ step: 'navLinks', navVisible })

  // graph at 200%
  await page.goto('http://192.168.1.12:5173/showcase/graph/collection-public-works?collectionId=collection-public-works', { waitUntil: 'networkidle' })
  await page.waitForTimeout(400)
  results.steps.push({ step: 'graphZoom', zoom: await call('get'), metrics: await metrics() })
  await page.screenshot({ path: `${outDir}/graph-200.png` })

  // reset
  results.steps.push({ step: 'reset', resp: await call('set', 0) })
} catch (e) {
  results.error = String(e && e.stack || e)
} finally {
  await context.close()
  fs.rmSync(profile, { recursive: true, force: true })
  results.profileRemoved = !fs.existsSync(profile)
}
fs.writeFileSync(`${outDir}/results.json`, JSON.stringify(results, null, 2))
console.log(JSON.stringify(results, null, 2))
