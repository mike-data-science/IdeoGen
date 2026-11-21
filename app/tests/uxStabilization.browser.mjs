// Run against the production build with PLAYWRIGHT_MODULE pointing at an installed Playwright module.
// Real-source checks are read-only; cleanup requests below use an isolated in-memory API fixture.
import test from 'node:test'
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const base = process.env.UI_TEST_URL || 'http://127.0.0.1:8000'
const identity = process.env.UI_TEST_IDENTITY || 'source_identity_186ad3ede7866fa0'
let browser
let realLibrary
const apiPath = `/api/video-intelligence/library/${identity}`
test.before(async () => {
  browser = await chromium.launch({ headless: true })
  const result = await fetch(`${base}/api/video-intelligence/library?visibility=all`)
  realLibrary = await result.json()
})
test.after(async () => { await browser?.close() })

test('real long-form Analyze mounts each panel once and playback/seek/zoom never refetch evidence', async () => {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  const counts = {}
  const errors = []
  page.on('request', request => {
    const path = new URL(request.url()).pathname
    if (path.startsWith(apiPath)) counts[path] = (counts[path] || 0) + 1
  })
  page.on('pageerror', error => errors.push(error.message))
  await page.goto(`${base}/#video-intelligence/analyze/${identity}`)
  await page.locator('.vi-transcript-scroll').waitFor()
  await page.getByText('3 reference shorts', { exact: true }).waitFor()
  assert.equal(await page.locator('.vi-transcript').count(), 1)
  assert.equal(await page.locator('.vi-story, .vi-visual, .vi-audio').count(), 0)
  assert.equal(await page.locator('.vi-source-timeline').count(), 1)
  for (const label of ['Story', 'Visual', 'Audio', 'Transcript']) {
    await page.getByRole('tab', { name: label, exact: true }).click()
    await page.locator(`#vi-inspector-panel .vi-${label.toLowerCase()} h2`).waitFor()
    assert.equal(await page.locator('#vi-inspector-panel > section').count(), 1)
  }
  const expected = ['', '/analysis-status', '/story', '/transcript', '/visual', '/audio']
  const snapshot = () => Object.fromEntries(expected.map(path => [path || '/item', counts[apiPath + path] || 0]))
  assert.deepEqual(Object.values(snapshot()), expected.map(() => 1))
  const initial = snapshot()
  await page.waitForTimeout(5000)
  await page.getByRole('slider', { name: 'Seek source within visible window' }).fill('60')
  await page.getByRole('button', { name: 'Fit source', exact: true }).click()
  await page.getByRole('slider', { name: 'Seek source within visible window' }).fill('995')
  await page.getByRole('button', { name: 'Zoom in', exact: true }).click()
  await page.getByRole('button', { name: 'Zoom out', exact: true }).click()
  await page.locator('.vi-transcript-scroll button').first().click()
  const video = page.locator('.vi-analyze-preview video')
  assert.equal(await video.count(), 1)
  await video.evaluate(async element => { element.muted = true; element.currentTime = 995; element.dispatchEvent(new Event('timeupdate')); element.dispatchEvent(new Event('seeked')); await element.play() })
  await page.waitForTimeout(2000)
  const playedTime = await video.evaluate(element => { element.pause(); return element.currentTime })
  assert(playedTime > 995, 'Real source playback advances the shared playhead')
  assert.deepEqual(snapshot(), initial)
  assert.deepEqual(errors, [])
  console.log('Real 49:39 request counts after idle/playback/seek/zoom:', snapshot())
  await page.screenshot({ path: '/tmp/vi-analyze-stabilized.png' })
  await page.close()
})

test('real Library opens Source Workspace; deep reload and browser back preserve routing and three shorts', async () => {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  await page.goto(`${base}/#video-intelligence/library`)
  await page.getByRole('combobox', { name: 'Learning', exact: true }).selectOption('yes')
  await page.locator(`[data-source-id="${identity}"] .vi-item-open`).click()
  assert.equal(new URL(page.url()).hash, `#video-intelligence/source/${identity}`)
  await page.getByRole('heading', { name: 'Overview', exact: true }).waitFor()
  await page.locator('.vi-workspace-header').getByText('Analysis complete', { exact: true }).waitFor()
  assert.equal(await page.locator('.vi-dialog[open]').count(), 0)
  await page.reload()
  await page.getByRole('button', { name: 'Shorts (3)', exact: true }).click()
  await page.locator('.vi-source-shorts li').first().waitFor()
  assert.equal(await page.locator('.vi-source-shorts li').count(), 3)
  await page.locator('.vi-workspace-tabs').getByRole('link', { name: 'Analyze', exact: true }).click()
  await page.locator('.vi-source-timeline').waitFor()
  await page.goBack()
  await page.locator('.vi-workspace').waitFor()
  await page.getByRole('button', { name: '← Back to Library', exact: true }).click()
  await page.locator('.vi-items').waitFor()
  assert.equal(await page.locator('.vi-items .vi-source-actions').count(), 0)
  const check = await (await fetch(`${base}${apiPath}/removal-check`)).json()
  assert.equal(check.removable, false)
  assert(check.classifications.includes('HAS_LEARNING_DATA'))
  console.log('Protected real source classifications:', check.classifications)
  await page.screenshot({ path: '/tmp/vi-library-stabilized.png' })
  await page.close()
})

async function fixturePage() {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  const template = realLibrary.items[0]
  let items = Array.from({ length: 27 }, (_, n) => ({ ...template, identity_id: `fixture-${n}`, source_title: `Fixture source ${n}`, visibility_state: 'active', thumbnail_url: null,
    local_available: n === 0, dataset_source_ids: n === 0 ? ['protected-dataset'] : [], short_count: n === 0 ? 3 : 0, identity_state: 'unresolved' }))
  const mutations = []
  await page.route('**/api/video-intelligence/library**', async route => {
    const request = route.request()
    const url = new URL(request.url())
    const match = url.pathname.match(/\/library\/([^/]+)\/(removal-check|remove|archive)$/)
    if (!match) return route.fulfill({ json: { items, count: items.length } })
    const [, id, action] = match
    const protectedSource = id === 'fixture-0'
    if (action === 'removal-check') {
      if (id === 'fixture-2') return route.fulfill({ status: 503, json: { detail: 'Unavailable' } })
      return route.fulfill({ json: { schema_version: 'source_removal_v1', identity_id: id, removable: !protectedSource,
        classifications: protectedSource ? ['HAS_LOCAL_MEDIA', 'HAS_ANALYSIS', 'HAS_LEARNING_DATA', 'HAS_LINKED_WORK'] : ['SAFE_METADATA_ONLY'], relationships: [], reasons: [], local_media: [] } })
    }
    mutations.push({ id, action })
    if (action === 'remove' && protectedSource) return route.fulfill({ status: 409, json: { detail: 'Protected' } })
    if (action === 'remove') items = items.filter(item => item.identity_id !== id)
    else items = items.map(item => item.identity_id === id ? { ...item, visibility_state: 'archived' } : item)
    return route.fulfill({ json: { status: 'removed', identity_id: id, visibility_state: 'archived' } })
  })
  await page.goto(`${base}/#video-intelligence/library`)
  await page.locator('.vi-item').first().waitFor()
  await page.getByRole('button', { name: 'Select', exact: true }).click()
  return { page, mutations }
}

test('selection supports 27 cards and bulk removal only submits eligible sources; unknown is protected', async () => {
  const { page, mutations } = await fixturePage()
  while (await page.getByRole('button', { name: /Show more sources/ }).count()) await page.getByRole('button', { name: /Show more sources/ }).click()
  assert.equal(await page.locator('.vi-selection-check input').count(), 27)
  await page.locator('.new-main').evaluate(element => { element.scrollTop = 1100 })
  const toolbar = await page.locator('.vi-selection-toolbar').boundingBox()
  const header = await page.locator('.new-topbar').boundingBox()
  assert(toolbar.y >= header.y + header.height, 'Sticky cleanup actions stay below the workspace header')
  for (const n of [0, 1, 2, 24]) await page.locator(`[data-source-id="fixture-${n}"] input[type=checkbox]`).check()
  await page.getByText('4 selected', { exact: true }).waitFor()
  await page.getByRole('button', { name: 'Remove eligible', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: '4 sources selected' })
  await dialog.getByText('2 can be permanently removed · 2 protected or unresolved', { exact: true }).waitFor()
  await dialog.getByText(/Protected by learning data/).waitFor()
  await dialog.getByText('Unknown or unresolved relationships', { exact: true }).waitFor()
  await page.screenshot({ path: '/tmp/vi-bulk-eligibility.png' })
  await page.keyboard.press('Escape')
  await dialog.waitFor({ state: 'hidden' })
  assert.deepEqual(mutations, [])
  await page.getByRole('button', { name: 'Remove eligible', exact: true }).click()
  await dialog.getByText('2 can be permanently removed · 2 protected or unresolved', { exact: true }).waitFor()
  await dialog.getByRole('button', { name: 'Remove 2 eligible', exact: true }).click()
  await dialog.waitFor({ state: 'hidden' })
  assert.deepEqual(mutations.map(row => row.id).sort(), ['fixture-1', 'fixture-24'])
  assert.equal(await page.locator('[data-source-id="fixture-0"]').count(), 1)
  assert.equal(await page.locator('[data-source-id="fixture-2"]').count(), 1)
  await page.getByRole('button', { name: 'Clear', exact: true }).click()
  await page.getByText('0 selected', { exact: true }).waitFor()
  await page.close()
})

test('bulk archive includes protected sources, updates discovery and keeps archived cards visible through filter', async () => {
  const { page, mutations } = await fixturePage()
  for (const n of [0, 1]) await page.locator(`[data-source-id="fixture-${n}"] input[type=checkbox]`).check()
  await page.getByRole('button', { name: 'Archive', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: 'Archive 2 selected sources?' })
  await dialog.getByRole('button', { name: 'Archive', exact: true }).click()
  await dialog.waitFor({ state: 'hidden' })
  assert.equal(mutations.filter(row => row.action === 'archive').length, 2)
  assert.equal(await page.locator('[data-source-id="fixture-0"]').count(), 0)
  await page.getByRole('combobox', { name: 'Library visibility', exact: true }).selectOption('archived')
  assert.equal(await page.locator('.vi-item').count(), 2)
  await page.close()
})
