import test from 'node:test'
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
// Production preview avoids development Strict Mode's deliberate effect replay.
const ui = process.env.UI_TEST_URL || 'http://127.0.0.1:4174'
const reads = process.env.READ_ONLY_API_URL || 'http://127.0.0.1:8000'
const identity = 'source_identity_186ad3ede7866fa0'
const path = `/api/video-intelligence/library/${identity}`
let browser, real
test.before(async () => {
  browser = await chromium.launch({ headless: true })
  real = await (await fetch(reads + path + '/intelligence')).json()
})
test.after(async () => { await browser?.close() })

async function pageWithReads() {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  await page.route('**/api/video-intelligence/**', async route => {
    if (route.request().method() !== 'GET') return route.abort()
    const response = await fetch(reads + new URL(route.request().url()).pathname)
    await route.fulfill({ status: response.status, contentType: 'application/json', body: await response.text() })
  })
  return page
}

test('49:39 intelligence and empty historical runs stay compact, cached and reload-safe', async () => {
  const page = await pageWithReads(), counts = {}, errors = []
  page.on('request', r => { const p = new URL(r.url()).pathname; if (p.startsWith(path)) counts[p] = (counts[p] || 0) + 1 })
  page.on('pageerror', e => errors.push(e.message))
  await page.goto(`${ui}/#video-intelligence/source/${identity}`)
  await page.getByRole('heading', { name: 'Overview', exact: true }).waitFor()
  await page.locator('.vi-workspace-tabs').getByRole('link', { name: 'Analyze', exact: true }).click()
  await page.getByRole('tab', { name: 'Intelligence', exact: true }).click()
  await page.getByText('Cached evidence · no persisted DNA snapshot', { exact: true }).waitFor()
  assert.equal(real.status.analysis_state, 'complete')
  assert.equal(real.status.dna_run_id, null)
  await page.getByRole('tab', { name: 'Runs', exact: true }).click()
  await page.getByText(/No recorded runs for this source/).waitFor()
  const before = { ...counts }
  await page.getByRole('tab', { name: 'Transcript', exact: true }).click()
  await page.locator('.vi-transcript-scroll li button').first().click()
  await page.getByRole('slider', { name: 'Move visible source window' }).fill('950')
  await page.getByRole('slider', { name: 'Seek source within visible window' }).fill('995')
  await page.getByRole('button', { name: 'Zoom in', exact: true }).click()
  await page.getByRole('tab', { name: 'Intelligence', exact: true }).click()
  await page.getByRole('tab', { name: 'Runs', exact: true }).click()
  const video = page.locator('.vi-analyze-preview video')
  await video.evaluate(async node => { node.muted = true; await node.play() })
  await page.waitForTimeout(900)
  await video.evaluate(node => node.pause())
  assert.deepEqual(counts, before, 'Seeking, playback, zoom and tabs do not refetch')
  assert.equal(counts[path + '/intelligence'], 1)
  assert.equal(counts[path + '/analysis-status'], 1)
  assert.equal(await page.locator('.vi-reference-row').count(), 3)
  assert(await page.locator('.new-main').evaluate(node => node.scrollHeight) < 2200)
  await page.goBack(); await page.getByRole('heading', { name: 'Overview', exact: true }).waitFor()
  await page.goForward(); await page.getByRole('tab', { name: 'Runs', exact: true }).waitFor()
  assert.equal(await page.getByRole('tab', { name: 'Runs', exact: true }).getAttribute('aria-selected'), 'true')
  assert.equal(counts[path + '/intelligence'], 1)
  await page.reload(); await page.getByRole('tab', { name: 'Intelligence', exact: true }).click()
  await page.getByText('Cached evidence · no persisted DNA snapshot', { exact: true }).waitFor()
  for (const width of [1440, 1920, 760]) {
    await page.setViewportSize({ width, height: 1000 })
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false)
  }
  await page.screenshot({ path: '/tmp/vi-source-intelligence-v1.png', fullPage: true })
  assert.deepEqual(errors, [])
  console.log('Read-only real-source requests before reload:', before)
  await page.close()
})

test('fixture latest failure preserves DNA, run detail, explicit retry and terminal polling stop', async () => {
  const page = await pageWithReads(), counts = {}, posts = []
  const first = { analysis_run_id: 'fixture-A', job_id: real.status.job_id, created_at: 100, completed_at: 101, status: 'completed', schema_version: 2, analyzer_version: '2.3.0', pipeline_version: '0.1.0', config_fingerprint: 'fixture', artifact_path: 'fixture', duration_s: 2979.021, dna_availability: 'available', summary: [], provenance: { asr: { model: 'fixture' } }, stage_states: [], stage_state_scope: 'unavailable', failure: null, evidence_availability: { transcript: 'available', story: 'missing', visual: 'unknown', audio: 'unknown' } }
  const second = { ...first, analysis_run_id: 'fixture-B', status: 'failed', created_at: 200, completed_at: 201, dna_availability: 'missing', failure: { stage: 'source_analysis', summary: 'Analysis failed during source analysis.' } }
  const third = { ...first, analysis_run_id: 'fixture-C', created_at: 300, completed_at: 301 }
  let phase = 'failed', polls = 0
  const state = () => ({ ...real.status, analysis_state: phase === 'failed' ? 'failed' : phase === 'running' ? 'running' : 'complete', status: phase === 'failed' ? 'failed' : phase === 'running' ? 'running' : 'completed', latest_run: phase === 'failed' ? second : third, latest_successful_run: phase === 'complete' ? third : first, dna_run: phase === 'complete' ? third : first, dna_run_id: phase === 'complete' ? third.analysis_run_id : first.analysis_run_id, dna_schema_version: 2, current_run: phase === 'running' ? third : null, has_usable_previous_analysis: phase !== 'complete', current_stage: phase === 'running' ? 'source_analysis' : null })
  await page.route(`**${path}/analysis-status`, async route => {
    counts.status = (counts.status || 0) + 1
    if (phase === 'running' && ++polls >= 2) phase = 'complete'
    await route.fulfill({ json: state() })
  })
  await page.route(`**${path}/intelligence`, route => {
    counts.intelligence = (counts.intelligence || 0) + 1
    return route.fulfill({ json: { ...real, status: state(), retry_supported: phase === 'failed', summary_origin: 'persisted_dna', runs: phase === 'complete' ? [third, second, first] : [second, first] } })
  })
  await page.route(`**${path}/retry`, route => {
    posts.push(route.request().method()); phase = 'running'
    return route.fulfill({ status: 202, json: { ...state(), status: 'queued' } })
  })
  await page.goto(`${ui}/#video-intelligence/source/${identity}/analyze`)
  await page.getByRole('tab', { name: 'Runs', exact: true }).click()
  await page.locator('.vi-run-select').first().waitFor()
  await page.locator('.vi-workspace-state').getByText('Latest run failed — previous analysis available', { exact: true }).waitFor()
  await page.locator('.vi-run-select').first().click()
  await page.getByText('Analysis failed during source analysis. Stage: source_analysis.', { exact: true }).waitFor()
  await page.getByText('Technical details and provenance', { exact: true }).click()
  await page.getByText('fixture-B', { exact: true }).waitFor()
  const before = { ...counts }
  await page.locator('.vi-run-select').first().click(); await page.locator('.vi-run-select').last().click()
  assert.deepEqual(counts, before, 'Run expansion uses loaded data')
  await page.getByRole('button', { name: 'Use previous analysis', exact: true }).click()
  assert.equal(await page.getByRole('tab', { name: 'Intelligence', exact: true }).getAttribute('aria-selected'), 'true')
  await page.getByRole('button', { name: 'Retry analysis', exact: true }).dblclick()
  await page.locator('.vi-workspace-state').getByText('Analysis complete', { exact: true }).waitFor()
  assert.deepEqual(posts, ['POST'])
  const terminal = counts.status
  await page.waitForTimeout(2400)
  assert.equal(counts.status, terminal, 'Polling stops on terminal state')
  assert(counts.intelligence <= 3)
  await page.close()
})
