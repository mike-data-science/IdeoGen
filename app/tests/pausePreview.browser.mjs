import test from 'node:test'
import assert from 'node:assert/strict'
import { chromium } from 'playwright'

test('trim previews ignore late plans and keep overlay timing and project image URLs', async () => {
  const browser = await chromium.launch({
    headless: true, channel: process.env.PLAYWRIGHT_CHANNEL || (process.platform === 'win32' ? 'msedge' : undefined),
  })
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
    const base = process.env.UI_TEST_URL || 'http://127.0.0.1:5173'
    await page.route(url => url.origin !== new URL(base).origin || url.pathname.endsWith('.mp4'), route => route.abort())
    page.setDefaultTimeout(60_000)
    await page.goto(`${base}/?demo=1#dashboard`, { waitUntil: 'domcontentloaded' })
    await page.locator('#root button').first().waitFor()
    await page.evaluate(() => {
      const demoFetch = window.fetch.bind(window)
      window.pauseRequests = []
      window.fetch = async (input, init) => {
        if (String(input).endsWith('/edit/pause-preview')) {
          return new Promise(resolve => window.pauseRequests.push({ draft: JSON.parse(init.body), resolve }))
        }
        const response = await demoFetch(input, init)
        if (!String(input).endsWith('/edit/context')) return response
        const context = await response.json()
        if (!context.edit.overlays.length) context.edit.overlays = [{
          id: 'time-test', query: 'Speech cue', source: 'upload', image_path: '/demo-media/fixture.png',
          start: 2.6, end: 3.8, x: .5, y: .04, scale: .38, animation: 'none', phrase: '',
        }]
        return Response.json(context)
      }
      window.finishPauseRequest = (index, status, reason) => {
        const { draft, resolve } = window.pauseRequests[index]
        const middle = draft.start + 2
        resolve(new Response(JSON.stringify({
          cuts: [{ start: middle, end: middle + 1, active: true, kept: false, reason, kept_pause_indexes: [] }],
          ranges: [[draft.start, middle], [middle + 1, draft.end]],
        }), { status, headers: { 'Content-Type': 'application/json' } }))
      }
      location.hash = '#project/demo-conversation/clip/0/edit'
    })
    const play = page.getByRole('button', { name: 'Play preview' })
    await play.waitFor()
    const handle = page.locator('.tl-handle').first()
    const dragTo = async fraction => {
      await handle.dispatchEvent('mousedown', { button: 0 })
      await page.locator('.timeline').evaluate((rail, position) => {
        const { left, width } = rail.getBoundingClientRect()
        window.dispatchEvent(new MouseEvent('mousemove', { clientX: left + width * position }))
        window.dispatchEvent(new MouseEvent('mouseup'))
      }, fraction)
    }
    await dragTo(.2)
    await page.waitForFunction(() => window.pauseRequests.length === 1)
    assert.equal(await play.isDisabled(), true)
    await dragTo(.35)
    await page.waitForFunction(() => window.pauseRequests.length === 2)
    await page.evaluate(() => window.finishPauseRequest(1, 200, 'Current cut'))
    await page.locator('[title="Current cut — click to keep"]').waitFor()
    await page.evaluate(() => window.finishPauseRequest(0, 200, 'Old cut'))
    assert.equal(await play.isEnabled(), true)

    // The monitor reads the same keep intervals as the loaded cut markers.
    const seek = await page.evaluate(() => {
      const video = document.querySelector('.monitor-src')
      const start = window.pauseRequests[1].draft.start
      let time = start + 2.25
      let paused = true
      Object.defineProperties(video, {
        currentTime: { get: () => time, set: value => { time = value } },
        paused: { get: () => paused },
        seeking: { get: () => false },
      })
      video.play = async () => { paused = false }
      video.pause = () => { paused = true }
      return start + 3
    })
    await play.click()
    await page.waitForFunction(time => document.querySelector('.monitor-src').currentTime === time, seek)
    assert.equal(await page.locator('[title^="Old cut"]').count(), 0)
    await page.getByRole('button', { name: 'Pause preview' }).click()

    const visual = page.locator('.monitor-ov-live')
    await page.evaluate(() => {
      const start = window.pauseRequests[1].draft.start
      document.querySelector('.monitor-src').currentTime = start + 3.7
    })
    await visual.waitFor({ state: 'attached' })
    await page.evaluate(() => {
      const start = window.pauseRequests[1].draft.start
      document.querySelector('.monitor-src').currentTime = start + 2.7
    })
    await visual.waitFor({ state: 'detached' })

    const marker = page.locator('.ov-rail .ov-item')
    const duration = await page.evaluate(() => {
      const { start, end } = window.pauseRequests[1].draft
      return end - start - 1
    })
    assert(Math.abs(await marker.evaluate(el => parseFloat(el.style.left)) - (2.6 / duration * 100)) < .001)
    await marker.evaluate(el => {
      const item = el.getBoundingClientRect()
      el.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, button: 0, clientX: item.left + item.width / 2 }))
      const rail = el.parentElement.getBoundingClientRect()
      window.dispatchEvent(new MouseEvent('mousemove', { clientX: rail.right + 20 }))
      window.dispatchEvent(new MouseEvent('mouseup'))
    })
    await page.waitForFunction(() => {
      const { left, width } = document.querySelector('.ov-item').style
      return Math.abs(parseFloat(left) + parseFloat(width) - 100) < .001
    })

    await dragTo(.45)
    await page.waitForFunction(() => window.pauseRequests.length === 3)
    await page.evaluate(() => window.finishPauseRequest(2, 503, 'Unavailable'))
    await page.getByRole('button', { name: 'Retry pause preview' }).click()
    await page.waitForFunction(() => window.pauseRequests.length === 4)
    await page.evaluate(() => window.finishPauseRequest(3, 200, 'Recovered cut'))
    await page.locator('[title="Recovered cut — click to keep"]').waitFor()
    assert.equal(await play.isEnabled(), true)

    const fixture = await page.evaluate(async () => {
      const { demoEditContext, demoJobs, demoResults } = await import('/src/demo/data.ts')
      return {
        context: demoEditContext('demo-conversation', 0),
        results: demoResults('demo-conversation'),
        jobs: demoJobs(),
      }
    })
    const overlayId = 'Speech / Română #1'
    fixture.context.edit.overlays = [{
      id: overlayId, query: 'Restored image', source: 'pexels',
      image_path: 'C:\\Old\\.ideogen\\jobs\\old-id\\overlays\\batch-a\\Imagine #1.png',
      start: 0, end: 4, x: .5, y: .04, scale: .38, animation: 'none', phrase: '',
    }]
    await page.route('**/api/**', async route => {
      const url = new URL(route.request().url())
      if (url.pathname.endsWith('/overlay-image')) {
        return route.fulfill({ status: 204 })
      }
      const payload = url.pathname.endsWith('/edit/context') ? fixture.context
        : url.pathname.endsWith('/results') ? fixture.results
          : url.pathname === '/api/jobs' ? fixture.jobs : { onboarded: true }
      await route.fulfill({ json: payload })
    })
    const assetResponse = page.waitForResponse(response => new URL(response.url()).pathname.endsWith('/overlay-image'))
    await page.goto(`${base}/?demo=0#project/demo-conversation/clip/0/edit`, { waitUntil: 'domcontentloaded' })
    const thumbnail = page.locator('.ov-card-thumb')
    await thumbnail.waitFor({ state: 'attached' })
    const image = new URL(await thumbnail.getAttribute('src'), base)
    assert.equal(image.pathname, '/api/jobs/demo-conversation/clips/0/overlay-image')
    assert.equal(image.searchParams.get('overlay_id'), overlayId)
    assert.equal(image.searchParams.has('draft_ref'), false)
    await visual.waitFor({ state: 'attached' })
    assert.equal(new URL(await visual.getAttribute('src'), base).href, image.href)
    assert.equal((await assetResponse).url(), image.href)
  } finally {
    await browser.close()
  }
})
