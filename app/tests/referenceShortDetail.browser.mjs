import test from 'node:test'
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const base = process.env.UI_TEST_URL || 'http://127.0.0.1:8000'
const identity = 'source_identity_186ad3ede7866fa0'
const root = `/api/video-intelligence/library/${identity}`
test('real three references: cached inspection, linked seeking, preserved workspace and unavailable baseline', async () => {
  const browser = await chromium.launch({ headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  try {
    const counts = {}, errors = []
    page.on('request', r => { const path = new URL(r.url()).pathname; if (path.startsWith(root)) counts[path] = (counts[path] || 0) + 1 })
    page.on('pageerror', e => errors.push(e.message))
    const overlay = await (await fetch(`${base}${root}/reference-shorts`)).json()
    const [recut, diagnostic, baseline] = overlay.shorts
    for (const short of [recut, diagnostic]) { assert.equal(short.alignment_state, 'known_generation'); assert.equal(short.retained_source_spans.length, 3) }
    assert.equal(baseline.alignment_state, 'unavailable')
    await page.goto(`${base}/#video-intelligence/analyze/${identity}`)
    await page.locator('.vi-transcript-scroll').waitFor()
    await page.getByRole('tab', { name: 'Story', exact: true }).click()
    await page.locator(`[data-short-id="${recut.short_id}"] .vi-reference-name`).click()
    await page.getByRole('button', { name: 'Inspect short', exact: true }).click()
    const detail = page.getByRole('region', { name: 'Reference short detail' })
    await detail.getByRole('tabpanel').getByText('known_generated_cut; not a transcript-verified Reverse Edit removal').first().waitFor()
    await page.getByRole('button', { name: 'Fit source', exact: true }).click()
    const spans = detail.locator('.vi-timeline-event.is-retained')
    assert.equal(await spans.count(), 3)
    await spans.nth(2).click()
    await page.waitForTimeout(300)
    assert.ok(Math.abs(await detail.getByLabel('Reference source player', {exact:true}).evaluate(v=>v.currentTime) - 994.24) < .1)
    assert.ok(Math.abs(await detail.getByLabel('Reference short player', {exact:true}).evaluate(v=>v.currentTime) - 5.033) < .1)
    const before = {...counts}
    for (const tab of ['Story', 'Visual', 'Captions', 'Audio', 'Review', 'Edit']) await detail.getByRole('tab', {name:tab,exact:true}).click()
    await detail.getByRole('button',{name:'Zoom in',exact:true}).click()
    await detail.getByLabel('Reference short player',{exact:true}).evaluate(v=>{v.currentTime=6;v.dispatchEvent(new Event('timeupdate'))})
    await page.waitForTimeout(800)
    assert.deepEqual(counts,before,'Inspector/playback/zoom must not refetch')
    await page.goBack()
    await page.locator('.vi-short-detail').waitFor({state:'detached'})
    assert.equal(await page.getByRole('tab',{name:'Story',exact:true}).getAttribute('aria-selected'),'true')
    await page.getByRole('button',{name:'Shorts (3)',exact:true}).click()
    for (const short of [diagnostic, baseline, recut]) {
      const rows = page.locator('.vi-source-shorts li')
      const index = overlay.shorts.findIndex(row=>row.short_id===short.short_id)
      await rows.nth(index).getByRole('button',{name:'Inspect short',exact:true}).click()
      await detail.getByRole('tabpanel').waitFor()
      await page.waitForFunction(() => !document.querySelector('.vi-short-detail [role="status"]')?.textContent?.includes('Loading recorded'))
      if (short===baseline) {
        await detail.getByText('Mapping unavailable. Players can be viewed independently.').waitFor()
        assert.equal(await detail.locator('.vi-timeline-event.is-retained').count(),0)
      }
      await detail.getByRole('button',{name:'Back to source workspace'}).click()
    }
    assert.equal(counts[`${root}/reference-shorts/${recut.short_id}`],1,'Reopened detail is cached')
    for (const name of ['transcript','story','visual','audio','reference-shorts']) assert.equal(counts[`${root}/${name}`],1,name)
    assert.deepEqual(errors,[])
    await page.locator('.vi-source-shorts li').first().getByRole('button',{name:'Inspect short',exact:true}).click()
    await page.reload()
    await detail.waitFor()
    await detail.getByRole('button',{name:'Fit source',exact:true}).click()
    assert.equal(await detail.locator('.vi-timeline-event.is-retained').count(),3,'Reload keeps inspection inside the same source')
  } finally { await browser.close() }
})
