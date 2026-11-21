import test from 'node:test'
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const base = process.env.UI_TEST_URL || 'http://127.0.0.1:8000'
const id = 'source_identity_186ad3ede7866fa0'
const root = `/api/video-intelligence/library/${id}`
let browser, shorts
const source = `#video-intelligence/source/${id}`
test.before(async () => {
  browser = await chromium.launch({ headless: true })
  shorts = (await (await fetch(base + root + '/reference-shorts')).json()).shorts
})
test.after(async () => { await browser?.close() })
async function newPage() {
  const page = await browser.newPage()
  await page.route('**/api/**', route => route.request().method() === 'GET' ? route.continue() : route.abort())
  await page.route('**/thumbnail*', route => route.fulfill({ status: 404 }))
  return page
}
const detail = page => page.getByRole('region', { name: 'Reference short detail' })
test('source-scoped deep links reconstruct all three shorts, reload and new tab without history state', async () => {
  const page = await newPage()
  try {
    for (const tab of ['', '/analyze', '/shorts']) {
      await page.goto(base + '/' + source + tab)
      await page.locator('#vi-source-title').waitFor()
      if (tab === '/analyze') await page.locator('.vi-transcript-scroll').waitFor()
      if (tab === '/shorts') assert.equal(await page.locator('.vi-source-shorts > li').count(), 3)
    }
    for (const short of shorts) {
      await page.goto(base + '/' + source + '/short/' + short.short_id)
      await detail(page).waitFor()
      assert.equal(short.alignment_state, short.short_id.includes('baseline') ? 'unavailable' : 'known_generation')
      if (short.alignment_state === 'known_generation') assert.equal(short.retained_source_spans.length, 3)
    }
    await page.evaluate(() => history.replaceState(null, '', location.href))
    await page.reload(); await detail(page).waitFor()
    const second = await newPage()
    await second.goto(page.url()); await detail(second).waitFor(); await second.close()
    await page.goto(base + '/' + source + '/short/not-a-linked-short')
    await page.getByText('Short not found for this source.', { exact: false }).waitFor()
    await page.goto(base + '/#video-intelligence/source/unknown-source')
    await page.getByText('Source could not load.', { exact: false }).waitFor()
  } finally { await page.close() }
})
test('tab/back/forward navigation preserves caches; legacy alias replaces URL', async () => {
  const page = await newPage(), counts = {}
  page.on('request', r => { const p = new URL(r.url()).pathname; if (p.startsWith(root)) counts[p] = (counts[p] || 0) + 1 })
  try {
    await page.goto(base + '/#video-intelligence/analyze/' + id)
    await page.locator('.vi-transcript-scroll').waitFor()
    assert.equal(new URL(page.url()).hash, source + '/analyze')
    await page.getByRole('button', { name: 'Shorts (3)', exact: true }).click()
    await page.locator('.vi-source-shorts > li').first().getByRole('button', { name: 'Inspect short', exact: true }).click()
    await detail(page).waitFor()
    await detail(page).getByRole('button', { name: 'Fit source', exact: true }).click()
    await detail(page).locator('.vi-timeline-event.is-retained').first().waitFor()
    await detail(page).getByText('Loading recorded evidence…', { exact: true }).waitFor({ state: 'hidden' })
    assert(new URL(page.url()).hash.startsWith(source + '/short/'))
    await page.goBack(); await page.locator('.vi-source-shorts').waitFor()
    await page.goForward(); await detail(page).waitFor()
    await detail(page).getByRole('button', { name: 'Back to source workspace' }).click()
    await page.locator('.vi-source-shorts').waitFor()
    await page.locator('.vi-workspace-tabs').getByRole('link', { name: 'Analyze', exact: true }).click()
    await page.locator('.vi-transcript-scroll').waitFor()
    const before = { ...counts }
    await page.getByRole('button', { name: 'Fit source', exact: true }).click()
    await page.getByRole('slider', { name: 'Seek source within visible window' }).fill('995')
    await page.getByRole('button', { name: 'Zoom in', exact: true }).click()
    await page.waitForTimeout(800)
    assert.deepEqual(counts, before)
    for (const suffix of ['', '/analysis-status', '/transcript', '/story', '/visual', '/audio', '/reference-shorts']) assert.equal(counts[root + suffix], 1, suffix)
    const detailRequests = Object.entries(counts).filter(([key]) => key.startsWith(root + '/reference-shorts/'))
    assert.equal(detailRequests.length, 1); assert.equal(detailRequests[0][1], 1)
  } finally { await page.close() }
})
test('Review canonical handoff and browser Back restore queue; archived/probable stay distinct', async () => {
  const page = await newPage()
  try {
    await page.goto(base + '/#video-intelligence/review')
    await page.getByLabel('Status', { exact: true }).selectOption('all')
    await page.getByRole('button', { name: 'Review short', exact: true }).first().click()
    await detail(page).waitFor()
    assert(new URL(page.url()).hash.startsWith(source + '/short/'))
    await page.goBack()
    await page.getByLabel('Status', { exact: true }).waitFor()
    assert.equal(await page.getByLabel('Status', { exact: true }).inputValue(), 'all')
    const item = await (await fetch(base + root)).json()
    await page.route(base + root, route => route.fulfill({ json: { ...item, visibility_state: 'archived' } }))
    await page.goto(base + '/' + source)
    await page.getByText('Archived', { exact: true }).waitFor()
    const library = await (await fetch(base + '/api/video-intelligence/library?visibility=all')).json()
    const probable = library.items.filter(item => item.identity_state === 'probable')
    assert(probable.length >= 2)
    for (const item of probable) {
      await page.goto(base + '/#video-intelligence/source/' + item.identity_id)
      await page.locator('#vi-source-title').waitFor()
      assert.equal(new URL(page.url()).hash, '#video-intelligence/source/' + item.identity_id)
    }
    await page.goto(base + '/#video-intelligence/source/' + probable.find(item => item.identity_id !== id).identity_id + '/short/' + shorts[0].short_id)
    await page.getByText('Short not found for this source.', { exact: false }).waitFor()
  } finally { await page.close() }
})
test('Library card uses canonical source context and Back retraces Shorts/detail/source/Library', async () => {
  const page = await newPage()
  try {
    await page.goto(base + '/#video-intelligence/library')
    await page.getByLabel('Library visibility').selectOption('all')
    await page.locator('.vi-items').waitFor()
    const card = page.locator(`[data-source-id="${id}"] .vi-item-open`)
    while (!await card.count() && await page.getByRole('button', { name: 'Show more sources', exact: false }).count()) {
      await page.getByRole('button', { name: 'Show more sources', exact: false }).click()
    }
    await card.click()
    await page.getByRole('heading', { name: 'Overview', exact: true }).waitFor()
    assert.equal(new URL(page.url()).hash, source)
    await page.getByRole('button', { name: 'Shorts (3)', exact: true }).click()
    await page.locator('.vi-source-shorts > li').first().getByRole('button', { name: 'Inspect short', exact: true }).click()
    await detail(page).waitFor()
    await page.goBack(); await page.locator('.vi-source-shorts').waitFor()
    assert.equal(new URL(page.url()).hash, source + '/shorts')
    await page.goBack(); await page.getByRole('heading', { name: 'Overview', exact: true }).waitFor()
    assert.equal(new URL(page.url()).hash, source)
    await page.goBack(); await page.locator('.vi-items').waitFor()
    assert.equal(new URL(page.url()).hash, '#video-intelligence/library')
  } finally { await page.close() }
})
