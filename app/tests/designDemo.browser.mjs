import test from 'node:test'
import assert from 'node:assert/strict'
import { chromium } from 'playwright'

test('design demo exposes completed clips, blocks processing, and keeps real data separate', async () => {
  const browser = await chromium.launch({ headless: true, channel: process.env.PLAYWRIGHT_CHANNEL || (process.platform === 'win32' ? 'msedge' : undefined) })
  try {
    const page = await browser.newPage()
    const requests = [], errors = []
    page.on('request', request => { if (new URL(request.url()).pathname.startsWith('/api/')) requests.push(request.url()) })
    page.on('pageerror', error => errors.push(error.message))
    const base = process.env.UI_TEST_URL || 'http://127.0.0.1:5173'
    await page.goto(`${base}/?demo=1#dashboard`, { waitUntil: 'networkidle' })
    assert.equal(await page.locator('.project-gallery-card').count(), 6)
    const result = await page.evaluate(async () => {
      const before = await fetch('/api/jobs').then(response => response.json())
      const blocked = await fetch('/api/jobs', { method: 'POST', body: '{}' })
      return { completed: before.every(job => job.status === 'done' && job.clip_count > 0), blocked: blocked.status }
    })
    assert.equal(result.completed, true)
    assert.equal(result.blocked, 409)
    await page.goto(`${base}/?demo=1#project/demo-conversation/clip/0/edit`, { waitUntil: 'networkidle' })
    assert(await page.getByRole('button', { name: 'Demo · rendering off' }).isDisabled())
    await page.reload({ waitUntil: 'networkidle' })
    assert(await page.getByRole('button', { name: 'Demo · rendering off' }).isVisible())
    assert.deepEqual(requests, [])
    // Returning to real mode must consult its own provider/cache, never the samples.
    await page.route('**/api/**', route => route.fulfill({ contentType: 'application/json', body: route.request().url().endsWith('/jobs') ? '[]' : '{"connected":false}' }))
    await page.goto(`${base}/?demo=0#dashboard`, { waitUntil: 'networkidle' })
    await page.getByRole('button', { name: 'Try sample projects' }).waitFor()
    assert.equal(await page.locator('.project-gallery-card').count(), 0)
    assert(requests.some(url => new URL(url).pathname === '/api/jobs'))
    assert.deepEqual(errors, [])
  } finally { await browser.close() }
})
