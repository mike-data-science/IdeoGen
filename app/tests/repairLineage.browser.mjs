import test from 'node:test'
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const base = process.env.UI_TEST_URL || 'http://127.0.0.1:8000'
const identity = 'source_identity_186ad3ede7866fa0'
const root = `/api/video-intelligence/library/${identity}`
let browser, overlay

test.before(async () => {
  browser = await chromium.launch({ headless: true })
  overlay = await (await fetch(base + root + '/reference-shorts')).json()
})
test.after(async () => { await browser?.close() })
async function safePage() {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  // App startup can attempt unrelated account sync. Block every real write.
  await page.route('**/api/**', route => route.request().method() === 'GET' ? route.continue() : route.abort())
  await page.route('**/thumbnail*', route => route.fulfill({ status: 404 }))
  return page
}
const routeFor = short => `${base}/#video-intelligence/source/${identity}/short/${short.short_id}`

test('real short: empty lineage, no automatic repair and request count stable during inspection', async () => {
  const page = await safePage(), requests = [], errors = []
  page.on('request', r => { if (r.url().includes(root)) requests.push(new URL(r.url()).pathname) })
  page.on('pageerror', e => errors.push(e.message))
  try {
    const short = overlay.shorts[0]
    await page.goto(routeFor(short))
    await page.getByText('No correction lineage recorded.', { exact: true }).waitFor()
    assert.equal(await page.getByRole('button', { name: 'Create repair request', exact: true }).count(), 0)
    await page.getByRole('button', { name: 'Fit source', exact: true }).click()
    const before = [...requests]
    for (const tab of ['Visual', 'Audio', 'Review', 'Story', 'Edit']) await page.getByRole('tab', { name: tab, exact: true }).click()
    await page.getByRole('button', { name: 'Zoom in', exact: true }).click()
    await page.getByRole('button', { name: 'Zoom out', exact: true }).click()
    await page.getByRole('button', { name: 'Fit source', exact: true }).click()
    await page.locator('.vi-short-detail .vi-timeline-event.is-retained').last().click()
    await page.waitForTimeout(700)
    assert.deepEqual(requests, before)
    for (const name of ['transcript', 'story', 'visual', 'audio', 'reference-shorts']) assert.equal(requests.filter(path => path === `${root}/${name}`).length, 1)
    assert.equal(requests.filter(path => path.endsWith('/lineage')).length, 1)
    assert.deepEqual(errors, [])
    await page.reload()
    await page.getByText('No correction lineage recorded.', { exact: true }).waitFor()
  } finally { await page.close() }
})

test('fixture Needs Fix: explicit one-time append, structured intent and read-only request history', async () => {
  const page = await safePage(), short = overlay.shorts[0], writes = []
  const path = root + `/reference-shorts/${short.short_id}`
  const initial = await (await fetch(base + path + '/lineage')).json()
  let data = { ...initial, current_review_status: 'needs_fix', can_request: true, triggering_review_id: 'fixture-needs-fix' }
  await page.route('**' + path + '/lineage', route => route.fulfill({ json: data }))
  await page.route('**' + path + '/repair-requests', async route => {
    const body = route.request().postDataJSON(); writes.push(body)
    const record = { ...body, schema_version: 'repair_request_v1', repair_record_id: body.repair_request_id + ':revision:0', revision: 0,
      status: 'requested', created_at: '2026-10-10T00:00:00Z', parent_short_id: short.short_id, source_identity: identity }
    data = { ...data, lineage: { current: { short_id: short.short_id }, parent: null, root: { short_id: short.short_id }, depth: 0, status: 'original', children: [] },
      requests: [{ current: record, history: [record], triggering_review: { label: { status: 'needs_fix' } } }] }
    await route.fulfill({ status: 201, json: record })
  })
  try {
    await page.goto(routeFor(short))
    await page.getByRole('button', { name: 'Create repair request', exact: true }).click()
    assert.equal(writes.length, 0)
    await page.getByRole('checkbox', { name: 'caption text', exact: true }).check()
    await page.getByLabel('Correction note (optional)', { exact: true }).fill('Fix this word, not the media yet.')
    await page.getByRole('button', { name: 'Save repair request', exact: true }).dblclick()
    await page.getByText('Repair requested. The original short is unchanged; no correction has been generated.', { exact: true }).waitFor()
    assert.equal(writes.length, 1)
    assert.deepEqual(writes[0].requested_changes, [{ dimension: 'caption_text' }])
    assert.equal(writes[0].triggering_review_id, 'fixture-needs-fix')
    assert.ok(writes[0].repair_request_id.startsWith('repair_'))
    await page.getByText('Original · 1 repair request', { exact: true }).click()
    await page.getByText('requested · caption text', { exact: true }).click()
    await page.getByText('Fix this word, not the media yet.', { exact: true }).waitFor()
    for (const width of [1440, 1920, 760]) {
      await page.setViewportSize({ width, height: 1000 })
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false)
    }
    await page.setViewportSize({ width: 1440, height: 1000 })
    await page.screenshot({ path: '/tmp/vi-repair-request-v1.png', fullPage: true })
  } finally { await page.close() }
})

test('fixture successor version links retain source context and do not request on tab changes', async () => {
  const page = await safePage(), short = overlay.shorts[1], parent = overlay.shorts[0]
  const path = root + `/reference-shorts/${short.short_id}/lineage`, calls = []
  const initial = await (await fetch(base + path)).json()
  await page.route('**' + path, route => {
    calls.push(route.request().url())
    return route.fulfill({ json: { ...initial, lineage: { current: { short_id: short.short_id }, parent: { short_id: parent.short_id, display_title: parent.display_title },
      root: { short_id: parent.short_id, display_title: parent.display_title }, depth: 1, status: 'fulfilled', children: [] } } })
  })
  try {
    await page.goto(routeFor(short))
    await page.getByText('Corrected version · generation 1 · 0 repair requests', { exact: true }).click()
    const history = page.getByRole('region', { name: 'Version history', exact: true })
    assert.equal(await history.getByRole('link').first().getAttribute('href'), `#video-intelligence/source/${identity}/short/${parent.short_id}`)
    for (const tab of ['Audio', 'Review', 'Edit']) await page.getByRole('tab', { name: tab, exact: true }).click()
    await page.waitForTimeout(500)
    assert.equal(calls.length, 1)
  } finally { await page.close() }
})
