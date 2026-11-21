import test from 'node:test'
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const ui = process.env.UI_TEST_URL || 'http://127.0.0.1:4174', reads = process.env.READ_ONLY_API_URL || 'http://127.0.0.1:8002'
const identity = 'source_identity_186ad3ede7866fa0', source = `/api/video-intelligence/library/${identity}`
let browser, real, learning, creators, drafts
const read = async path => { const r = await fetch(reads + path); assert.equal(r.status, 200); return r.json() }
test.before(async () => { browser = await chromium.launch({ headless: true }); real = await read(source); learning = await read(source + '/learning'); creators = await read('/api/video-intelligence/creators'); drafts = await read('/api/video-intelligence/learning?section=intakes') })
test.after(async () => { await browser?.close() })
async function setup() {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } }), counts = {}, writes = [], errors = []
  page.setDefaultTimeout(25000)
  page.on('pageerror', e => errors.push(e.message))
  page.on('request', r => { const u = new URL(r.url()); if (u.pathname.startsWith('/api/video-intelligence/')) counts[u.pathname + u.search] = (counts[u.pathname + u.search] || 0) + 1; if (u.pathname.startsWith('/api/') && r.method() !== 'GET') writes.push(u.pathname) })
  await page.route('**/api/**', async route => {
    const r = route.request(), u = new URL(r.url())
    if (r.method() !== 'GET') return route.abort()
    if (!u.pathname.startsWith('/api/video-intelligence/')) return route.fulfill({ status: 404, json: {} })
    const response = await fetch(reads + u.pathname + u.search)
    await route.fulfill({ status: response.status, contentType: 'application/json', body: await response.text() })
  })
  return { page, counts, writes, errors }
}
async function navigate(page, hash) { await page.evaluate(value => { location.hash = value }, hash) }
async function hashIs(page, hash) { await page.waitForFunction(value => location.hash === value, hash) }

test('legacy Analyzer source and Dataset short resolve real long source; evidence requests remain stable', async () => {
  const { page, counts, writes, errors } = await setup()
  await page.goto(ui + '/#video-intelligence/library')
  await page.getByRole('heading', { name: 'Your source library', exact: true }).waitFor()
  await navigate(page, '#analyzer/detail/' + real.analyzer_job_ids[0])
  await hashIs(page, `#video-intelligence/source/${identity}/analyze`)
  await page.getByRole('tab', { name: 'Transcript', exact: true }).click()
  await page.locator('.vi-transcript-scroll li button').first().waitFor()
  const evidence = () => Object.fromEntries(Object.entries(counts).filter(([url]) => /\/(transcript|story|visual|audio|analysis-status)$/.test(url)))
  const before = evidence()
  for (const resource of ['transcript', 'story', 'visual', 'audio', 'analysis-status']) assert.equal(before[`${source}/${resource}`], 1, resource)
  await page.locator('.vi-transcript-scroll li button').first().click()
  await page.evaluate(() => { const v = document.querySelector('video'); if (v) { v.currentTime = 980; v.dispatchEvent(new Event('timeupdate')); v.dispatchEvent(new Event('pause')) } })
  await page.getByRole('tab', { name: 'Intelligence', exact: true }).click()
  await page.getByRole('region', { name: 'Source intelligence', exact: true }).waitFor()
  await page.getByRole('button', { name: 'Zoom in', exact: true }).click()
  await page.getByRole('button', { name: 'Fit source', exact: true }).click()
  await page.waitForTimeout(900); assert.deepEqual(evidence(), before)
  await page.goBack(); await hashIs(page, '#video-intelligence/library')
  const short = learning.items[0].short_id
  await navigate(page, '#dataset/short/' + short)
  await hashIs(page, `#video-intelligence/source/${identity}/short/${encodeURIComponent(short)}`)
  await page.getByRole('region', { name: 'Reference short detail' }).waitFor()
  await page.reload(); await page.getByRole('heading', { name: /recorded short evidence/ }).waitFor()
  const detailBefore = { ...counts }
  await page.getByRole('tab', { name: 'Visual', exact: true }).click()
  await page.getByRole('tab', { name: 'Audio', exact: true }).click()
  await page.getByRole('button', { name: 'Zoom in', exact: true }).click()
  await page.waitForTimeout(800); assert.deepEqual(counts, detailBefore)
  console.log('Evidence requests per initial source mount:', before)
  assert.deepEqual(writes, []); assert.deepEqual(errors, [])
  await page.close()
})

test('legacy overview Review Compare creator and saved drafts redirect without disappearing', async () => {
  const { page, writes, errors } = await setup()
  const cases = [
    ['#analyzer', '#video-intelligence/library', 'Your source library'],
    ['#analyzer-sources', '#video-intelligence/discover', 'Discover'],
    ['#dataset', '#video-intelligence/learning', 'Learning from real edits'],
    ['#dataset/review', '#video-intelligence/review', 'Review queue'],
    ['#dataset/compare', '#video-intelligence/compare', 'Compare edits'],
  ]
  for (const [legacy, canonical, heading] of cases) {
    await page.goto(ui + '/' + legacy); await hashIs(page, canonical)
    await page.getByRole('heading', { name: heading, exact: true }).waitFor()
  }
  if (creators.creators.length) {
    const creator = creators.creators[0]
    await page.goto(ui + '/#analyzer-source-detail/' + creator.id)
    await hashIs(page, '#video-intelligence/creator/' + creator.id)
    await page.getByRole('region', { name: 'Creator catalog' }).waitFor()
    await page.locator('.vi-catalog-grid li').first().waitFor()
  }
  const draft = drafts.items.find(row => !row.identity_id)
  assert(draft, 'Real unresolved draft must remain addressable')
  await page.goto(ui + '/#dataset/intake/' + draft.batch_id)
  await hashIs(page, '#video-intelligence/intake/' + draft.batch_id)
  await page.getByRole('heading', { name: 'Saved reference intake', exact: true }).waitFor()
  await page.getByRole('button', { name: 'Continue saved intake', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: 'Add to your library', exact: true })
  await dialog.waitFor()
  assert.equal(await dialog.getByLabel('Video URL').inputValue(), draft.source_url)
  await page.keyboard.press('Escape'); await dialog.waitFor({ state: 'hidden' })
  assert.equal(await page.getByRole('button', { name: 'Continue saved intake', exact: true }).evaluate(node => node === document.activeElement), true)
  await page.reload(); await page.getByRole('button', { name: 'Continue saved intake', exact: true }).waitFor()
  await page.goto(ui + '/#dataset/short/not-real?source=unrelated')
  await page.getByText('This legacy record could not be matched', { exact: false }).waitFor()
  await page.getByRole('link', { name: 'Open Learning', exact: true }).waitFor()
  assert.deepEqual(writes, []); assert.deepEqual(errors, [])
  await page.close()
})

test('compact research activity stops polling terminal jobs and retries only by explicit fixture action', async () => {
  const { page, counts, writes } = await setup()
  let status = 'failed'
  await page.route('**/api/video-intelligence/research-activity?*', r => r.fulfill({ json: { schema_version: 'research_activity_v1', items: [{ id: 1, catalog_title: 'Fixture research', creator_display_name: 'Fixture', status, can_retry: status === 'failed', current_stage: null, source_route: null }], total: 1, active_count: status === 'failed' ? 0 : 1, offset: 0, limit: 20 } }))
  await page.route('**/api/analyzer/research-queue/1/retry', async r => { status = 'queued'; await r.fulfill({ json: { id: 1, status } }) })
  await page.goto(ui + '/#analyzer-research-queue')
  await hashIs(page, '#video-intelligence/discover/activity')
  await page.getByRole('button', { name: 'Retry research', exact: true }).waitFor()
  const before = { ...counts }; await page.waitForTimeout(5300); assert.deepEqual(counts, before)
  await page.getByRole('button', { name: 'Retry research', exact: true }).dblclick()
  await page.getByText('Fixture · queued', { exact: false }).waitFor()
  assert.deepEqual(writes, ['/api/analyzer/research-queue/1/retry'])
  assert.equal(await page.getByRole('button', { name: 'Retry research', exact: true }).count(), 0)
  await page.close()
})

test('creator catalog metadata controls use existing writes and local filters issue no requests', async () => {
  const { page, counts, writes } = await setup()
  const creator = creators.creators[0]; assert(creator)
  await page.route('**/api/analyzer/source-videos/*/references', r => r.fulfill({ json: {} }))
  await page.goto(ui + '/#video-intelligence/creator/' + creator.id)
  await page.locator('.vi-catalog-grid li').first().waitFor()
  const before = { ...counts }
  await page.getByRole('searchbox', { name: 'Search videos', exact: true }).fill('nothing matches this fixture')
  await page.getByText('No videos match these filters.', { exact: true }).waitFor()
  await page.getByRole('searchbox', { name: 'Search videos', exact: true }).fill('')
  assert.deepEqual(counts, before)
  const card = page.locator('.vi-catalog-grid li').first()
  await card.getByText('Catalog annotations', { exact: true }).click()
  await card.getByRole('checkbox', { name: 'Catalog reference', exact: true }).click()
  assert.equal(writes.length, 1)
  await page.getByRole('button', { name: 'Select videos', exact: true }).click()
  await page.locator('.vi-catalog-checkbox input').first().check()
  await page.getByText('1 selected', { exact: true }).waitFor()
  await page.close()
})

test('final navigation has one intelligence shell, source contextual Analyze, responsive focus and natural Back', async () => {
  const { page, writes, errors } = await setup()
  await page.goto(ui + `/#video-intelligence/source/${identity}/learning`)
  await page.locator('.vi-learning-records > li').first().waitFor()
  const sidebar = page.locator('.new-nav')
  assert.equal(await sidebar.getByRole('button', { name: 'Analyzer', exact: true }).count(), 0)
  assert.equal(await sidebar.getByRole('button', { name: 'Dataset', exact: true }).count(), 0)
  const nav = page.getByRole('navigation', { name: 'Video Intelligence sections' })
  assert.deepEqual(await nav.getByRole('link').allTextContents(), ['Library', 'Discover', 'Review', 'Compare', 'Learning'])
  for (const width of [900, 1440, 1920]) { await page.setViewportSize({ width, height: 1000 }); assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false) }
  await page.keyboard.press('Tab'); assert.notEqual(await page.evaluate(() => document.activeElement.tagName), 'BODY')
  await page.locator('.vi-learning-records').getByRole('link', { name: 'Open Short Detail', exact: true }).first().click()
  await page.getByRole('region', { name: 'Reference short detail' }).waitFor()
  await page.goBack(); await hashIs(page, `#video-intelligence/source/${identity}/learning`)
  await page.locator('.vi-learning-records').getByRole('link', { name: 'Compare', exact: true }).first().click()
  await page.getByRole('heading', { name: 'Compare edits', exact: true }).waitFor()
  await page.goBack(); await hashIs(page, `#video-intelligence/source/${identity}/learning`)
  await page.goForward(); await page.getByRole('heading', { name: 'Compare edits', exact: true }).waitFor()
  await page.goBack(); await hashIs(page, `#video-intelligence/source/${identity}/learning`)
  assert.deepEqual(await page.locator('.vi-workspace-tabs').locator('button, a').allTextContents(), ['Overview', 'Analyze', 'Shorts (3)', 'Learning'])
  await page.screenshot({ path: '/tmp/vi-retirement-source.png', fullPage: true })
  assert.deepEqual(writes, []); assert.deepEqual(errors, [])
  await page.close()
})


test('Review and Discover reach the canonical source context with Back and Forward', async () => {
  const { page, counts, writes, errors } = await setup()
  await page.goto(ui + '/#dataset/review')
  await hashIs(page, '#video-intelligence/review')
  await page.getByRole('combobox', { name: 'Status', exact: true }).selectOption('all')
  await page.getByRole('button', { name: /^(Review short|Inspect short)$/ }).first().click()
  await page.getByRole('region', { name: 'Reference short detail' }).waitFor()
  assert((await page.evaluate(() => location.hash)).startsWith(`#video-intelligence/source/${identity}/short/`))
  await page.goBack(); await hashIs(page, '#video-intelligence/review')
  assert.equal(await page.getByRole('combobox', { name: 'Status', exact: true }).inputValue(), 'all')
  const creator = creators.creators[0]
  await page.goto(ui + '/#video-intelligence/creator/' + creator.id)
  await page.locator('.vi-catalog-grid li').first().waitFor()
  const link = page.getByRole('link', { name: 'Open source', exact: true }).first()
  const destination = await link.getAttribute('href'); await link.click()
  await hashIs(page, destination)
  await page.getByRole('navigation', { name: 'Source workspace', exact: true }).waitFor()
  await page.goBack(); await hashIs(page, '#video-intelligence/creator/' + creator.id)
  await page.goForward(); await hashIs(page, destination)
  const before = { ...counts }; await page.waitForTimeout(1000); assert.deepEqual(counts, before)
  assert.deepEqual(writes, []); assert.deepEqual(errors, [])
  await page.close()
})
