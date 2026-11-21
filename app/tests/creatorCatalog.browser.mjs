import test from 'node:test'
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const base = process.env.UI_TEST_URL || 'http://127.0.0.1:8000'
const endpoint = '/api/video-intelligence/creators'
let browser, catalog, creator

test.before(async () => {
  browser = await chromium.launch({ headless: true })
  catalog = await (await fetch(base + endpoint)).json()
  creator = await (await fetch(base + endpoint + '/' + catalog.creators[0].id)).json()
})
test.after(async () => { await browser?.close() })
async function safePage() {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  await page.route('**/api/**', route => route.request().method() === 'GET' ? route.continue() : route.abort())
  await page.route('**/thumbnail*', route => route.fulfill({ status: 404 }))
  return page
}
const path = () => '#video-intelligence/creator/' + creator.id
const videoRow = (page, video) => page.locator(`[data-video-id="${video.id}"]`)

test('real Discover and Creator: local search/filters, verified source handoff and browser history', async () => {
  const page = await safePage(), requests = [], errors = []
  page.on('request', r => { if (new URL(r.url()).pathname.startsWith(endpoint)) requests.push(new URL(r.url()).pathname) })
  page.on('pageerror', e => errors.push(e.message))
  try {
    await page.goto(base + '/#video-intelligence/discover')
    await page.getByRole('heading', { name: creator.display_name, exact: true }).waitFor()
    assert.equal(requests.length, 1)
    await page.getByRole('searchbox', { name: 'Search creators or channels' }).fill('no-such-creator')
    await page.getByText('No creators match this search.', { exact: true }).waitFor()
    await page.getByRole('searchbox', { name: 'Search creators or channels' }).fill(creator.videos[0].title.slice(0, 12))
    await page.getByRole('heading', { name: creator.display_name, exact: true }).waitFor()
    assert.equal(requests.length, 1)
    await page.locator('.vi-creator-list a').first().click()
    await page.getByRole('heading', { name: creator.display_name, exact: true }).waitFor()
    await page.locator('.vi-catalog-grid li').first().waitFor()
    assert.equal(new URL(page.url()).hash, path())
    assert.equal(await page.locator('.vi-catalog-grid li').count(), creator.video_count)
    assert.equal(requests.length, 2)
    await page.getByRole('combobox', { name: 'Source link', exact: true }).selectOption('verified')
    assert.equal(await page.locator('.vi-catalog-grid li').count(), 4)
    await page.getByRole('combobox', { name: 'Media', exact: true }).selectOption('available')
    await page.getByRole('combobox', { name: 'Analysis', exact: true }).selectOption('analyzed')
    await page.getByRole('combobox', { name: 'Sort', exact: true }).selectOption('newest')
    const verified = creator.videos.find(video => video.identity_state === 'verified')
    await page.getByRole('searchbox', { name: 'Search videos' }).fill(verified.title.slice(0, 15))
    assert.equal(requests.length, 2)
    const row = videoRow(page, verified)
    await row.getByRole('link', { name: 'Open source', exact: true }).click()
    await page.getByRole('button', { name: 'Back to Library' }).waitFor()
    assert.equal(new URL(page.url()).hash, '#video-intelligence/source/' + verified.source_identity)
    await page.goBack()
    await page.locator('.vi-catalog-grid li').first().waitFor()
    await videoRow(page, verified).getByRole('link', { name: 'Analyze', exact: true }).click()
    await page.getByLabel('Evidence inspector').waitFor()
    assert.equal(new URL(page.url()).hash, '#video-intelligence/source/' + verified.source_identity + '/analyze')
    await page.goBack(); await page.locator('.vi-catalog-grid li').first().waitFor()
    const after = requests.length
    await page.waitForTimeout(800)
    assert.equal(requests.length, after)
    await page.goForward(); await page.getByLabel('Evidence inspector').waitFor()
    await page.goBack(); await page.locator('.vi-catalog-grid li').first().waitFor()
    await page.reload(); await page.locator('.vi-catalog-grid li').first().waitFor()
    assert.equal(new URL(page.url()).hash, path())
    for (const width of [1440, 1920, 760]) {
      await page.setViewportSize({ width, height: 1000 })
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false)
    }
    await page.setViewportSize({ width: 1440, height: 1000 })
    await page.screenshot({ path: '/tmp/vi-creator-catalog-v1.png', fullPage: true })
    assert.deepEqual(errors, [])
  } finally { await page.close() }
})

test('fixture creator: probable links stay separate, unknowns/empty states and many videos are local', async () => {
  const page = await safePage()
  const real = creator.videos[0]
  const fixture = { ...creator, id: 99, display_name: 'Fixture creator', video_count: 47,
    videos: Array.from({ length: 47 }, (_, i) => ({ ...real, id: i + 1, title: `Fixture video ${i + 1}`,
      source_identity: null, identity_state: i === 0 ? 'probable' : 'unresolved', local_available: null, analysis_available: false,
      duration_sec: i === 0 ? 2979 : null, possible_sources: i === 0 ? [{ identity_id: 'possible-only', state: 'probable' }] : [] })) }
  let reads = 0
  await page.route('**' + endpoint + '/99', route => { reads++; return route.fulfill({ json: fixture }) })
  try {
    await page.goto(base + '/#video-intelligence/creator/99')
    await page.getByRole('heading', { name: 'Fixture creator', exact: true }).waitFor()
    assert.equal(await page.locator('.vi-catalog-grid li').count(), 30)
    await page.getByRole('button', { name: 'Show more (17)', exact: true }).click()
    assert.equal(await page.locator('.vi-catalog-grid li').count(), 47)
    await page.getByRole('combobox', { name: 'Source link', exact: true }).selectOption('probable')
    const row = page.locator('.vi-catalog-grid li')
    assert.equal(await row.count(), 1)
    await row.getByText('Possible match · not merged', { exact: true }).waitFor()
    assert.equal(await row.getByRole('link', { name: 'Open source', exact: true }).count(), 0)
    assert.equal(await row.getByRole('link', { name: 'View possible source', exact: true }).getAttribute('href'), '#video-intelligence/source/possible-only')
    await row.getByText('49:39', { exact: false }).waitFor()
    await page.getByRole('searchbox', { name: 'Search videos' }).fill('absent')
    await page.getByText('No videos match these filters.', { exact: true }).waitFor()
    await page.waitForTimeout(500)
    assert.equal(reads, 1)
  } finally { await page.close() }
})
