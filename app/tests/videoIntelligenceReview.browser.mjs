import test from 'node:test'
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const base = process.env.UI_TEST_URL || 'http://127.0.0.1:8000'
let browser
test.before(async () => { browser = await chromium.launch({ headless: true }) })
test.after(async () => { await browser?.close() })

test('real read-only queue filters, cached detail and return state have bounded requests', async () => {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  page.setDefaultTimeout(10000)
  const requests = {}, errors = []
  page.on('request', request => { const url = new URL(request.url()); if (url.pathname.startsWith('/api/video-intelligence/')) requests[url.pathname] = (requests[url.pathname] || 0) + 1 })
  page.on('pageerror', error => errors.push(error.message))
  // Writes are prohibited in the real-registry regression.
  await page.route('**/api/dataset/reviews', route => route.abort())
  await page.route('**/thumbnail', route => route.fulfill({ status: 404 }))
  try {
    await page.goto(`${base}/#video-intelligence/review`)
    await page.getByText('Nothing needs attention', { exact: true }).waitFor()
    assert.equal(requests['/api/video-intelligence/review'], 1)
    await page.getByLabel('Status', { exact: true }).selectOption('all')
    await page.locator('.vi-review-row').first().waitFor()
    assert.equal(await page.locator('.vi-review-row').count(), 3)
    const realSourceIdentity = (await (await fetch(`${base}/api/video-intelligence/review?status=all`)).json()).items[0].source_identity
    const before = { ...requests }
    await page.waitForTimeout(900)
    assert.deepEqual(requests, before, 'Idle queue must not refetch')
    await page.locator('.vi-review-row').first().getByRole('button', { name: 'Review short', exact: true }).click()
    const detail = page.getByRole('region', { name: 'Reference short detail' })
    await detail.getByRole('heading', { name: 'Human review', exact: true }).waitFor()
    await detail.getByLabel('Judgment', { exact: true }).waitFor()
    assert.equal(await detail.getByLabel('Judgment', { exact: true }).inputValue(), '', 'Approval is not preselected')
    await page.waitForTimeout(700)
    const loaded = { ...requests }
    for (const name of ['Story', 'Visual', 'Captions', 'Audio', 'Review']) await detail.getByRole('tab', { name, exact: true }).click()
    await detail.getByRole('button', { name: 'Zoom in', exact: true }).click()
    await detail.getByLabel('Reference short player', { exact: true }).evaluate(player => { player.dispatchEvent(new Event('timeupdate')) })
    await page.waitForTimeout(800)
    assert.deepEqual(requests, loaded, 'Playback, zoom and tab changes never refetch evidence/review')
    await page.reload()
    await detail.getByRole('heading', { name: 'Human review', exact: true }).waitFor()
    await page.getByRole('button', { name: /Back to Review/ }).click()
    await page.locator('.vi-review-row').first().waitFor()
    assert.equal(await page.getByLabel('Status', { exact: true }).inputValue(), 'all')
    assert.equal(await page.locator('.vi-review-row').count(), 3)
    assert.deepEqual(errors, [])
    await page.screenshot({ path: '/tmp/vi-review-1440.png', fullPage: true })
    await page.goto(`${base}/#video-intelligence/source/${realSourceIdentity}`)
    await page.getByRole('button', { name: 'Shorts (3)', exact: true }).click()
    await page.locator('.vi-source-shorts li').first().getByRole('button', { name: 'Review', exact: true }).click()
    await detail.getByRole('heading', { name: 'Human review', exact: true }).waitFor()
    assert.deepEqual(errors, [])
  } finally { await page.close() }
})

test('43 fixture shorts paginate; filters fetch once; review write uses existing append endpoint only', async () => {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1000 } })
  page.setDefaultTimeout(10000)
  const real = await (await fetch(`${base}/api/video-intelligence/review?status=all`)).json()
  const template = real.items[0]
  const rows = Array.from({ length: 43 }, (_, index) => ({ ...template, short_id: index ? `fixture-${index}` : template.short_id, display_title: `Fixture short ${index + 1}`, current_status: index ? 'unreviewed' : 'needs_fix', correction_required: index === 0, review_count: 0, current_review: null, history: [], thumbnail_url: null }))
  let count = 0, saves = 0
  await page.route('**/api/video-intelligence/review?*', route => {
    count++
    const status = new URL(route.request().url()).searchParams.get('status')
    const items = status === 'needs_fix' ? rows.slice(0, 1) : rows
    return route.fulfill({ json: { schema_version: 'review_queue_v1', items, count: items.length, total: rows.length, status_counts: { unreviewed: 42, needs_fix: 1, approved: 0, rejected: 0 } } })
  })
  const item = { ...rows[0], can_review: true, review_options: { verdicts: ['approved', 'needs_fix', 'rejected'], reason_tags: ['caption_error'], issues: ['captions'] } }
  await page.route(`**/api/video-intelligence/review/${encodeURIComponent(template.short_id)}`, route => route.fulfill({ json: item }))
  await page.route('**/api/dataset/reviews', async route => {
    saves++
    const body = route.request().postDataJSON()
    assert.equal(body.status, 'needs_fix'); assert.deepEqual(body.reason_tags, ['caption_error']); assert.equal(body.note, 'Fixture note')
    item.current_status = body.status; item.correction_required = true
    item.history.push({ label_id: `fixture-label-${saves}`, example_id: null, position: null, storage: 'standalone', label: { ...body, created_at: '2026-10-10T00:00:00Z' } }); item.review_count++
    await new Promise(resolve => setTimeout(resolve, 150))
    return route.fulfill({ json: { label_id: `fixture-label-${saves}` } })
  })
  await page.route('**/thumbnail', route => route.fulfill({ status: 404 }))
  try {
    await page.goto(`${base}/#video-intelligence/review`)
    await page.locator('.vi-review-row').first().waitFor()
    assert.equal(await page.locator('.vi-review-row').count(), 30)
    await page.getByRole('button', { name: 'Show more shorts' }).click()
    assert.equal(await page.locator('.vi-review-row').count(), 43)
    assert.equal(count, 1)
    await page.getByLabel('Status', { exact: true }).selectOption('needs_fix')
    await page.waitForFunction(() => document.querySelectorAll('.vi-review-row').length === 1)
    assert.equal(count, 2)
    await page.getByRole('button', { name: 'Review short', exact: true }).click()
    const form = page.locator('.vi-review-form')
    await form.getByLabel('Judgment', { exact: true }).selectOption('needs_fix')
    await form.getByText('Reasons and issues (optional)', { exact: true }).click()
    await form.getByLabel('Reason tags', { exact: true }).selectOption(['caption_error'])
    await form.getByLabel('Note (optional)', { exact: true }).fill('Fixture note')
    await form.getByRole('button', { name: 'Save review', exact: true }).click()
    await form.getByText('Review saved. Correction needed; the short remains unchanged.', { exact: true }).waitFor()
    assert.equal(saves, 1)
    await form.getByText('Review history (1)', { exact: true }).click()
    await form.getByText('Fixture note', { exact: true }).waitFor()
  } finally { await page.close() }
})
