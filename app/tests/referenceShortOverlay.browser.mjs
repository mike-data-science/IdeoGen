// Real source checks use cached data only. Synthetic gap coverage intercepts the read-only overlay response.
import test from 'node:test'
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const base = process.env.UI_TEST_URL || 'http://127.0.0.1:8000'
const identity = 'source_identity_186ad3ede7866fa0'
const root = `/api/video-intelligence/library/${identity}`
let browser
let overlay
test.before(async () => {
  browser = await chromium.launch({ headless: true })
  overlay = await (await fetch(`${base}${root}/reference-shorts`)).json()
})
test.after(async () => { await browser?.close() })

test('real three-short overlay seeks source, exposes provenance, shares Shorts projection and never refetches on interaction', async () => {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  const requests = {}
  const errors = []
  page.on('request', request => { const path = new URL(request.url()).pathname; if (path.startsWith(root)) requests[path] = (requests[path] || 0) + 1 })
  page.on('pageerror', error => errors.push(error.message))
  await page.goto(`${base}/#video-intelligence/analyze/${identity}`)
  await page.locator('.vi-transcript-scroll').waitFor()
  await page.locator('.vi-reference-row').first().waitFor()
  assert.equal(await page.locator('.vi-reference-row').count(), 3)
  const [recut, diagnostic, baseline] = overlay.shorts
  assert.equal(recut.alignment_state, 'known_generation')
  assert.equal(recut.source_mapping_method, 'edit_timeline')
  assert.equal(diagnostic.alignment_state, 'known_generation')
  assert.equal(diagnostic.source_mapping_method, 'generated_source_mapping')
  assert.equal(baseline.alignment_state, 'unavailable')
  assert.deepEqual(recut.retained_source_spans.map(span => [span.source_start_s, span.source_end_s]), [[982.817, 986.2], [989.42, 991.07], [994.24, 1003.7]])
  const row = page.locator(`[data-short-id="${recut.short_id}"]`)
  assert.equal((await row.locator('.vi-timeline-lane').boundingBox()).x, (await page.locator('.is-story .vi-timeline-lane').boundingBox()).x, 'References and evidence share the same horizontal source axis')
  await row.locator('.vi-reference-name').click()
  await page.locator('.vi-reference-inspector').waitFor()
  const video = page.locator('.vi-analyze-preview video')
  await page.waitForFunction(() => Math.abs(document.querySelector('.vi-analyze-preview video').currentTime - 982.817) < .05)
  await row.locator('.is-retained').first().waitFor()
  assert.equal(await row.locator('.is-retained').count(), 3)
  const second = row.locator('.is-retained').nth(1)
  await second.click()
  assert(Math.abs(await video.evaluate(element => element.currentTime) - 989.42) < .05)
  await page.locator('.vi-reference-inspector').getByText('3 spans · 14.5s', { exact: true }).waitFor()
  assert((await page.locator('.vi-reference-moment-link').getAttribute('href')).endsWith('#t=3.383'))
  assert.equal(await page.locator('.vi-reference-inspector').getByRole('button', { name: 'Compare', exact: true }).isDisabled(), true)
  assert.equal(await page.locator('.vi-reference-inspector').getByRole('button', { name: 'Review', exact: true }).isDisabled(), true)
  assert.equal(await page.locator('.vi-moment-references li').count(), 2)
  for (const label of ['Story', 'Visual', 'Audio', 'Transcript']) await page.getByRole('tab', { name: label, exact: true }).click()
  await page.getByRole('button', { name: 'Fit source', exact: true }).click()
  assert.equal(await row.locator('.is-retained').count(), 3)
  const marks = await row.locator('.is-retained').evaluateAll(elements => elements.map(element => element.style.left))
  assert(Math.abs(parseFloat(marks[0]) - 982.817 / 2979.021 * 100) < .02)
  await page.getByRole('button', { name: 'Zoom in', exact: true }).click()
  await page.locator(`[data-short-id="${diagnostic.short_id}"] .vi-reference-name`).click()
  await page.locator('.vi-reference-inspector').getByText(/Generated source mapping/).waitFor()
  await video.evaluate(async element => { element.muted = true; await element.play() })
  await page.waitForTimeout(1200)
  await video.evaluate(element => element.pause())
  await page.screenshot({ path: '/tmp/vi-reference-overlay-inspector.png' })
  await page.locator(`[data-short-id="${baseline.short_id}"] .vi-reference-name`).click()
  await page.locator('.vi-reference-inspector').getByText('Unavailable', { exact: true }).waitFor()
  assert.equal(await page.locator(`[data-short-id="${baseline.short_id}"] .is-retained`).count(), 0)
  await page.getByRole('button', { name: 'Shorts (3)', exact: true }).click()
  await page.locator('.vi-source-shorts li').first().waitFor()
  assert.equal(await page.locator('.vi-source-shorts li').count(), 3)
  assert.equal(await page.locator('.vi-source-shorts').getByText('3 spans · 14.5s', { exact: true }).count(), 2)
  await page.waitForTimeout(1000)
  for (const suffix of ['', '/analysis-status', '/reference-shorts', '/transcript', '/story', '/visual', '/audio']) assert.equal(requests[root + suffix], 1, suffix || 'source')
  assert.deepEqual(errors, [])
  console.log('Real overlay/evidence requests after playback, seek, zoom, selection and tabs:', requests)
  await page.reload()
  await page.locator('.vi-reference-row').first().waitFor()
  assert.equal(await page.locator('.vi-reference-row').count(), 3)
  assert.equal(requests[root + '/reference-shorts'], 2, 'Exactly one additional overlay request after deep-link reload')
  await page.close()
})

test('candidate gaps remain dashed/unknown and verified removal stays distinct; additional shorts expand progressively', async () => {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  const fixture = { ...overlay.shorts[0], short_id: 'fixture', display_title: 'Partial reference', alignment_state: 'partial',
    mapping_state: 'partial_alignment', confidence: .6,
    retained_source_spans: [{ source_start_s: 10, source_end_s: 20, short_start_s: 0, short_end_s: 10, confidence: .6, evidence_type: 'alignment_observation' }],
    verified_removed_spans: [{ source_start_s: 20, source_end_s: 25, evidence_type: 'verified_removal', classification: 'verified_removed_gap' }],
    candidate_gaps: [{ source_start_s: 25, source_end_s: 30, evidence_type: 'unresolved_gap', classification: 'transcript_conflicted_gap' }] }
  const shorts = Array.from({ length: 9 }, (_, index) => ({ ...fixture, short_id: `fixture-${index}`, display_title: `Reference ${index}` }))
  await page.route(`**${root}/reference-shorts`, route => route.fulfill({ json: { ...overlay, shorts } }))
  await page.goto(`${base}/#video-intelligence/analyze/${identity}`)
  await page.locator('.vi-reference-row').first().waitFor()
  assert.equal(await page.locator('.vi-reference-row').count(), 6)
  const row = page.locator('[data-short-id="fixture-0"]')
  const candidate = row.locator('.is-unresolved_gap')
  const removed = row.locator('.is-verified_removal')
  assert.equal(await candidate.evaluate(element => getComputedStyle(element).borderTopStyle), 'dashed')
  assert.equal(await removed.evaluate(element => getComputedStyle(element).borderTopStyle), 'solid')
  await candidate.click()
  await page.locator('.vi-moment-references').getByText('Reference 0 · unresolved gap', { exact: true }).waitFor()
  assert.equal(await page.locator('.vi-reference-moment-link').count(), 0)
  await removed.click()
  await page.locator('.vi-moment-references').getByText('Reference 0 · verified removal', { exact: true }).waitFor()
  await page.getByRole('button', { name: 'Show more shorts (3)', exact: true }).click()
  assert.equal(await page.locator('.vi-reference-row').count(), 9)
  await page.close()
})

test('overlay can arrive before analysis status without falsely reporting missing transcript', async () => {
  const page = await browser.newPage()
  let release
  const pending = new Promise(resolve => { release = resolve })
  await page.route(`**${root}/analysis-status`, async route => { await pending; await route.continue() })
  await page.goto(`${base}/#video-intelligence/analyze/${identity}`)
  await page.locator('.vi-reference-row').first().waitFor()
  await page.locator('.vi-transcript').getByText('Loading transcript…', { exact: true }).waitFor()
  assert.equal(await page.getByText('Transcript not available', { exact: true }).count(), 0)
  release()
  await page.locator('.vi-transcript-scroll').waitFor()
  await page.close()
})
