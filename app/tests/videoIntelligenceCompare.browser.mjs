import test from 'node:test'
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const base = process.env.UI_TEST_URL || 'http://127.0.0.1:8000'
const id = 'source_identity_186ad3ede7866fa0'
const endpoint = `/api/video-intelligence/library/${id}/compare`
const source = `#video-intelligence/source/${id}`
let browser, projection, pair
const counts = requests => requests.filter(path => path.startsWith(endpoint)).length

test.before(async () => {
  browser = await chromium.launch({ headless: true })
  projection = await (await fetch(base + endpoint)).json()
  const [a, b] = projection.candidates
  pair = await (await fetch(base + endpoint + '?' + new URLSearchParams({ short_a: a.short_id, short_b: b.short_id }))).json()
})
test.after(async () => { await browser?.close() })
async function pageWithSafety() {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1080 } })
  await page.route('**/api/**', route => route.request().method() === 'GET' ? route.continue() : route.abort())
  await page.route('**/thumbnail*', route => route.fulfill({ status: 404 }))
  return page
}

test('real source comparison: canonical pair reload, three candidates, mapping honesty, playback requests and Back', async () => {
  const page = await pageWithSafety(), requests = [], writes = []
  page.on('request', r => { requests.push(new URL(r.url()).pathname); if (r.method() === 'POST' && new URL(r.url()).pathname === '/api/dataset/preferences') writes.push(r.url()) })
  try {
    assert.equal(projection.candidates.length, 3)
    assert.deepEqual(projection.candidates.map(row => row.alignment_state), ['known_generation', 'known_generation', 'unavailable'])
    await page.goto(base + '/' + source + '/compare')
    await page.getByLabel('Short A', { exact: true }).selectOption(projection.candidates[0].short_id)
    await page.getByLabel('Short B', { exact: true }).selectOption(projection.candidates[1].short_id)
    await page.getByRole('heading', { name: 'Observed evidence', exact: true }).waitFor()
    assert.equal(counts(requests), 2, 'One candidate read and one selected-pair read')
    assert(new URL(page.url()).hash.includes('?a='))
    for (const candidate of pair.candidates.slice(0, 2)) assert.equal(candidate.retained_source_spans.length, 3)
    assert.equal(await page.getByLabel('Short A player', { exact: true }).count(), 1)
    assert.equal(await page.getByLabel('Short B player', { exact: true }).count(), 1)
    const before = counts(requests)
    for (const label of ['Opening / story', 'Captions', 'Performance context']) await page.getByText(label, { exact: true }).click()
    await page.getByLabel('Short A player', { exact: true }).evaluate(video => { video.currentTime = 2; video.dispatchEvent(new Event('timeupdate')) })
    await page.getByRole('button', { name: 'Cannot compare', exact: true }).click()
    await page.getByText('Cannot compare: no preference was recorded.', { exact: true }).waitFor()
    await page.waitForTimeout(600)
    assert.equal(counts(requests), before); assert.deepEqual(writes, [])
    await page.getByLabel('Short B', { exact: true }).selectOption(projection.candidates[2].short_id)
    await page.getByRole('heading', { name: 'Observed evidence', exact: true }).waitFor()
    await page.locator('.vi-reference-facts').filter({ hasText: 'Mapping unavailable' }).waitFor()
    await page.goBack()
    await page.getByRole('heading', { name: 'Observed evidence', exact: true }).waitFor()
    assert.equal(await page.getByLabel('Short B', { exact: true }).inputValue(), projection.candidates[1].short_id)
    await page.reload()
    await page.getByRole('heading', { name: 'Observed evidence', exact: true }).waitFor()
    assert.equal(await page.getByLabel('Short A', { exact: true }).inputValue(), projection.candidates[0].short_id)
    for (const width of [1440, 1920, 760]) {
      await page.setViewportSize({ width, height: 1080 })
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth), false)
    }
    await page.setViewportSize({ width: 1440, height: 1080 }); await page.screenshot({ path: '/tmp/vi-compare-v1.png', fullPage: true })
  } finally { await page.close() }
})

test('fixture-only preference append: dynamic selection, abstain, duplicate-submit guard and history', async () => {
  const page = await pageWithSafety()
  const fixture = structuredClone(pair)
  fixture.candidates = Array.from({ length: 14 }, (_, i) => ({ ...fixture.candidates[0], short_id: `fixture_${i}`, display_title: `Fixture short ${i}`, media_url: null, thumbnail_url: null }))
  const a = fixture.candidates[0].short_id, b = fixture.candidates[1].short_id
  fixture.pair = { ...fixture.pair, a: { ...fixture.pair.a, ...fixture.candidates[0] }, b: { ...fixture.pair.b, ...fixture.candidates[1] }, can_save: true, history: [], preference_count: 0, latest_preference: null }
  let posts = 0
  await page.route('**/compare*', route => route.fulfill({ json: fixture }))
  await page.route('**/api/dataset/preferences', async route => {
    posts++
    const body = route.request().postDataJSON()
    assert.deepEqual(body, { short_a_id: a, short_b_id: b, outcome: 'A>B', reason_tags: [] })
    const record = { ...body, preference_id: 'fixture_preference', display_outcome: 'A>B', created_at: '2026-10-10T00:00:00Z', provenance: { source: 'fixture_only' } }
    fixture.pair.history.push(record); fixture.pair.preference_count++; fixture.pair.latest_preference = record
    await new Promise(resolve => setTimeout(resolve, 100)); await route.fulfill({ json: record })
  })
  try {
    await page.goto(base + '/' + source + '/compare?' + new URLSearchParams({ a, b }))
    await page.getByRole('heading', { name: 'Observed evidence', exact: true }).waitFor()
    assert.equal(await page.getByLabel('Short A', { exact: true }).locator('option').count(), 15)
    await page.getByRole('searchbox', { name: 'Find a short', exact: true }).fill('Fixture short 13')
    assert.equal(await page.getByLabel('Short A', { exact: true }).locator('option').count(), 3)
    await page.getByRole('button', { name: 'Cannot compare', exact: true }).click(); assert.equal(posts, 0)
    await page.getByRole('button', { name: 'A better', exact: true }).click()
    await page.getByRole('button', { name: 'Save preference', exact: true }).dblclick()
    await page.getByText('Preference appended. Earlier decisions remain unchanged.', { exact: true }).waitFor()
    await page.getByText('Preference history (1) · Latest: A better', { exact: true }).waitFor()
    assert.equal(posts, 1)
  } finally { await page.close() }
})
