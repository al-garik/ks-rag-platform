import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'
import { build } from 'vite'

const origin = 'http://recovery-fixture.test'
export async function openFixture(headed = false, source = './fixture.tsx') {
  const entry = fileURLToPath(new URL(source, import.meta.url))
  const result = await build({ configFile: false, logLevel: 'error', build: { write: false, rolldownOptions: { input: entry } } })
  const script = result.output.find(file => file.type === 'chunk').code
  const css = result.output.find(file => file.type === 'asset' && file.fileName.endsWith('.css')).source
  const browser = await chromium.launch({ headless: !headed,
    executablePath: process.env.CHROMIUM || execFileSync('which', ['chromium'], { encoding: 'utf8' }).trim() })
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, locale: 'en-US', colorScheme: 'light', reducedMotion: 'reduce' })
    page.setDefaultTimeout(5000)
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    await page.route('**/*', route => {
      if (route.request().url() === `${origin}/`) return route.fulfill({ contentType: 'text/html', body: '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><div id="root"></div><link rel="stylesheet" href="/fixture.css"><script type="module" src="/fixture.js"></script>' })
      if (route.request().url() === `${origin}/fixture.js`) return route.fulfill({ contentType: 'text/javascript', body: script })
      if (route.request().url() === `${origin}/fixture.css`) return route.fulfill({ contentType: 'text/css', body: css })
      return route.abort()
    })
    await page.goto(origin)
    return { browser, page, errors }
  } catch (error) { await browser.close(); throw error }
}
