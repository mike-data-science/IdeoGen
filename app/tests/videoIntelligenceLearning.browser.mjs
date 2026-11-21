import test from 'node:test'
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const ui = process.env.UI_TEST_URL || 'http://127.0.0.1:4174'
const reads = process.env.READ_ONLY_API_URL || 'http://127.0.0.1:8002'
const identity = 'source_identity_186ad3ede7866fa0', source = `/api/video-intelligence/library/${identity}`
let browser, real
const read = async path => { const response = await fetch(reads + path); assert.equal(response.status, 200); return response.json() }
test.before(async () => { browser = await chromium.launch({ headless: true }); real = await read(source + '/learning') })
test.after(async () => { await browser?.close() })
async function setup() {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } }), counts = {}, writes = [], errors = []
  page.setDefaultTimeout(20000)
  page.on('request', request => { const url = new URL(request.url()); if (url.pathname.startsWith('/api/video-intelligence/')) { const key = url.pathname + url.search; counts[key] = (counts[key] || 0) + 1; if (request.method() !== 'GET') writes.push(key) } })
  page.on('pageerror', e => errors.push(e.message))
  await page.route('**/api/video-intelligence/**', async route => {
    if (route.request().method() !== 'GET') return route.abort()
    const url = new URL(route.request().url()), response = await fetch(reads + url.pathname + url.search)
    await route.fulfill({ status: response.status, contentType: 'application/json', body: await response.text() })
  })
  // No real thumbnail generation, media access or Dataset writes in this regression.
  await page.route('**/api/dataset/**', route => route.fulfill({ json: {schema_version:'backup_status_v2',phase:'not_started',latest_run:null,latest_verified:null,history:[],connection:{connected:false,status:'NOT_CONFIGURED'},can_create:false,local_export_configured:false,legacy:{status:'restore_verified',scope:'Dataset only; not a complete VM backup'}} }))
  return { page, counts, writes, errors }
}

test('real learning counts, scoped history, canonical detail/review/compare and cached navigation', async () => {
  const { page, counts, writes, errors } = await setup()
  await page.goto(ui + '/#video-intelligence/learning')
  const learning = page.locator('.vi-learning')
  await learning.getByRole('heading', { name: 'Human feedback', exact: true }).waitFor()
  assert.equal(real.counts.reference_shorts, 3)
  assert.equal(real.counts.training_examples, 1)
  assert.equal(real.counts.reviews, 5)
  assert.equal(real.counts.preferences, 1)
  assert.equal(real.counts.performance, 0)
  await learning.getByRole('button', { name: 'Backups', exact: true }).click()
  await learning.getByRole('heading', {name:'Backups',exact:true}).waitFor()
  await learning.getByRole('button', { name: 'Overview', exact: true }).click()
  await learning.getByRole('button', { name: 'Backups', exact: true }).click()
  await learning.getByRole('heading', {name:'Backups',exact:true}).waitFor()
  assert.equal(counts['/api/video-intelligence/learning/health'], undefined)
  await learning.getByRole('button', { name: 'Sources', exact: true }).click()
  await learning.getByRole('link', { name: 'Open source learning' }).click()
  await learning.locator('.vi-learning-records > li').first().waitFor()
  assert.equal(await learning.locator('.vi-learning-records > li').count(), 3)
  await learning.locator('.vi-learning-short-image').first().getByText('Preview unavailable', { exact: true }).waitFor()
  const before = { ...counts }
  await page.waitForTimeout(700); assert.deepEqual(counts, before)
  for (const name of ['Examples', 'Human feedback', 'Preferences', 'Performance']) {
    await learning.getByRole('button', { name, exact: true }).click()
    await learning.locator('[role=status]').waitFor({ state: 'hidden' })
  }
  await learning.getByText('No performance records.', { exact: false }).waitFor()
  await learning.getByRole('button', { name: 'References', exact: true }).click()
  await learning.locator('.vi-learning-records').getByRole('link', { name: 'Open Short Detail', exact: true }).first().click()
  const detail = page.getByRole('region', { name: 'Reference short detail' })
  await detail.getByRole('heading', { name: /recorded short evidence/ }).waitFor()
  await page.goBack()
  await learning.getByRole('heading', { name: 'References', exact: false }).waitFor()
  assert.equal(counts[source + '/learning?section=shorts&offset=0'], 1)
  await learning.locator('.vi-learning-records').getByRole('link', { name: 'Review', exact: true }).first().click()
  await detail.getByRole('heading', { name: 'Human review', exact: true }).waitFor()
  await page.goBack()
  await learning.locator('.vi-learning-records').getByRole('link', { name: 'Compare', exact: true }).first().click()
  await page.getByRole('heading', { name: 'Compare edits', exact: true }).waitFor()
  await page.goBack(); await page.goForward(); await page.goBack()
  await learning.getByRole('button', { name: 'References', exact: true }).waitFor()
  assert.equal(counts[source + '/learning?section=shorts&offset=0'], 1)
  for (const width of [1440, 760, 390]) {
    await page.setViewportSize({ width, height: 1000 })
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false)
  }
  await page.setViewportSize({ width: 1440, height: 1000 }); await page.screenshot({ path: '/tmp/vi-learning-real-v1.png', fullPage: true })
  assert.deepEqual(writes, []); assert.deepEqual(errors, [])
  console.log('Read-only Learning counts:', real.counts, 'requests:', counts)
  await page.close()
})

test('explicit 11 URL fixture intake appends once, preserves partial results and stops polling', async () => {
  const { page, writes, errors } = await setup()
  let polls = 0, posted
  const status = { batch_id: 'collection_fixture_ui', phase: 'running', stage: 'queued', shorts: Object.fromEntries(Array.from({ length: 11 }, (_, i) => [`fixture-${i}`, { title: `Fixture reference ${i+1}`, status: 'queued' }])) }
  await page.route(`**${source}/reference-intakes`, async route => {
    posted = route.request().postDataJSON()
    assert.equal(posted.items.length, 11)
    assert.equal(posted.generate_asr, false); assert.equal(posted.local_visual, false)
    await new Promise(resolve => setTimeout(resolve, 300))
    await route.fulfill({ status: 202, json: status })
  })
  await page.route(`**${source}/reference-intakes/collection_fixture_ui`, route => {
    polls++
    return route.fulfill({ json: polls < 2 ? status : { ...status, phase: 'partial', shorts: { ...status.shorts, 'fixture-0': { title: 'Fixture reference 1', status: 'ready' }, 'fixture-1': { title: 'Fixture reference 2', status: 'failed', message: 'Authentication required.' }, 'fixture-2': { title: 'Fixture reference 3', status: 'partial' } } } })
  })
  await page.goto(ui + `/#video-intelligence/source/${identity}/learning`)
  await page.getByRole('button', { name: 'Add reference shorts', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: 'Add reference shorts', exact: true })
  await dialog.getByLabel('Video URLs · one per line').fill(Array.from({ length: 11 }, (_, i) => `https://youtube.com/watch?v=fixture${i}`).join('\n'))
  await dialog.getByRole('button', { name: 'Download & build evidence', exact: true }).dblclick()
  await page.getByRole('heading', { name: 'Reference intake · partial', exact: true }).waitFor()
  await page.getByText('Authentication required.', { exact: true }).waitFor()
  const terminal = polls
  await page.waitForTimeout(1800)
  assert.equal(polls, terminal)
  assert.equal(writes.length, 1); assert(!writes.some(url => /analyze|review|preferences/.test(url)))
  await page.getByRole('button', { name: 'Add reference shorts', exact: true }).click()
  await page.keyboard.press('Escape')
  await dialog.waitFor({ state: 'hidden' })
  assert.equal(await page.getByRole('button', { name: 'Add reference shorts', exact: true }).evaluate(node => node === document.activeElement), true)
  assert.deepEqual(errors, []); await page.close()
})

test('125 reference fixture paginates and cached sections bound requests and DOM', async () => {
  const { page, counts, writes } = await setup()
  await page.route(`**${source}/learning?*`, route => {
    const params = new URL(route.request().url()).searchParams, section = params.get('section'), offset = Number(params.get('offset'))
    return route.fulfill({ json: { ...real, section, offset, total: 125, items: section === 'shorts' ? Array.from({ length: Math.min(20, 125-offset) }, (_, i) => ({ ...real.items[0], short_id: `fixture-${offset+i}`, display_title: `Fixture reference ${offset+i+1}` })) : [], counts: { ...real.counts, reference_shorts: 125 } } })
  })
  await page.goto(ui + `/#video-intelligence/source/${identity}/learning`)
  await page.getByText('Page 1 of 7', { exact: true }).waitFor()
  assert.equal(await page.locator('.vi-learning-records > li').count(), 20)
  await page.getByRole('button', { name: 'Next', exact: true }).click()
  await page.getByText('Page 2 of 7', { exact: true }).waitFor()
  await page.getByRole('button', { name: 'Previous', exact: true }).click()
  await page.getByText('Page 1 of 7', { exact: true }).waitFor()
  const before = { ...counts }
  await page.locator('.vi-workspace-tabs').getByRole('link', { name: 'Analyze', exact: true }).click()
  await page.getByRole('tab', { name: 'Transcript', exact: true }).click()
  await page.locator('.vi-transcript-scroll li button').first().waitFor()
  await page.locator('.vi-workspace-tabs').getByRole('link', { name: 'Learning', exact: true }).click()
  assert.equal(await page.locator('.vi-learning-records > li').count(), 20)
  assert.equal(counts[source + '/learning?section=shorts&offset=0'], before[source + '/learning?section=shorts&offset=0'])
  await page.waitForTimeout(700)
  assert.deepEqual(writes, []); await page.close()
})

test('saved intake resumes explicitly, source context is checked and reload drops completed handoff', async () => {
  const { page, writes } = await setup()
  await page.route(`**${source}/reference-intakes/saved_fixture/attach`, route => route.fulfill({ status: 202, json: { batch_id: 'saved_fixture', phase: 'running', shorts: {} } }))
  await page.route(`**${source}/reference-intakes/saved_fixture`, route => route.fulfill({ json: { batch_id: 'saved_fixture', phase: 'finished', shorts: {} } }))
  await page.goto(ui + `/#video-intelligence/source/${identity}/learning?intake=saved_fixture`)
  await page.getByRole('button', { name: 'Attach & build evidence', exact: true }).waitFor()
  assert.equal(writes.length, 0)
  await page.getByRole('button', { name: 'Attach & build evidence', exact: true }).dblclick()
  await page.getByRole('heading', { name: 'Reference intake · finished', exact: true }).waitFor()
  assert.equal(writes.length, 1)
  assert(!page.url().includes('?intake='))
  await page.reload(); await page.locator('.vi-learning-records > li').first().waitFor()
  assert.equal(await page.getByRole('button', { name: 'Attach & build evidence', exact: true }).count(), 0)
  await page.close()
})
