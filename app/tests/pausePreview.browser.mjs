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
      window.framingRequests = []
      window.fetch = async (input, init) => {
        if (String(input).endsWith('/edit/pause-preview')) {
          return new Promise(resolve => window.pauseRequests.push({ draft: JSON.parse(init.body), resolve }))
        }
        if (window.deferFraming && String(input).endsWith('/edit/framing-preview')) {
          return new Promise(resolve => window.framingRequests.push({ draft: JSON.parse(init.body), resolve }))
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
      window.finishFramingRequest = (index, x) => {
        const { draft, resolve } = window.framingRequests[index]
        resolve(Response.json({ trajectory: { fps: 25, frames: [[x, 0, 608, 1080]],
          source_start: draft.start, source_end: draft.end, clock: 'source' } }))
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

    await page.evaluate(() => { window.deferFraming = true })
    await page.getByRole('button', { name: 'Framing', exact: true }).click()
    await page.getByRole('button', { name: 'Follow speaker', exact: true }).click()
    await page.waitForFunction(() => window.framingRequests.length === 1)
    await page.getByRole('button', { name: 'Fixed frame', exact: true }).click()
    await page.waitForFunction(() => window.framingRequests.length === 2)
    await page.evaluate(() => {
      const video = document.querySelector('.monitor-src')
      Object.defineProperties(video, { videoWidth: { value: 1920 }, videoHeight: { value: 1080 } })
      video.currentTime = window.framingRequests[1].draft.start + 1
      window.finishFramingRequest(1, 200)
    })
    await page.getByText('Framing preview from saved analysis').waitFor()
    const expectedCrop = () => {
      const stage = document.querySelector('.monitor-src-stage')
      const video = document.querySelector('.monitor-src')
      const matrix = new DOMMatrix(getComputedStyle(video).transform)
      return Math.abs(matrix.e + 200 * stage.clientHeight / 1080) < .02
    }
    await page.waitForFunction(expectedCrop)
    await page.evaluate(async () => {
      window.finishFramingRequest(0, 100)
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))
    })
    assert.equal(await page.evaluate(expectedCrop), true)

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
    fixture.context.pause_preview = { ranges: [[0, 2], [5, 30]], cuts: [] }
    fixture.context.edit_revision = '"loaded-edit"'
    fixture.context.published_framing = {
      fps: 1, frames: [50, 100, 150, 200].map(x => [x, 0, 608, 1080]),
      source_start: 0, source_end: 30, clock: 'output',
    }
    await page.route('**/api/**', async route => {
      const url = new URL(route.request().url())
      if (url.pathname.endsWith('/overlay-image')) {
        return route.fulfill({ status: 204 })
      }
      if (url.pathname.endsWith('/edits') && route.request().method() === 'PUT') {
        return route.fulfill({ json: { ok: true, edit_revision: '"saved-edit"' } })
      }
      if (url.pathname.endsWith('/clips/0/render')) {
        return route.fulfill({ status: 412, json: { detail: 'This clip changed in another editor.' } })
      }
      if (url.pathname.endsWith('/edit/caption-preview')) {
        const phrase = { words: ['Surviving phrase'], active: null }
        return route.fulfill({ json: {
          style: { position: { x: .6, y: .8 }, alignment: 'right' },
          cues: [
            { ...phrase, start: 2, end: 2.5 },
            { ...phrase, start: 2.5, end: 3, position: { x: .4, y: .5 } },
          ],
        } })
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
    await page.locator('.monitor-src').evaluate(video => {
      Object.defineProperties(video, { currentTime: { value: 5, writable: true }, videoWidth: { value: 1920 }, videoHeight: { value: 1080 } })
    })
    await page.waitForFunction(() => {
      const stage = document.querySelector('.monitor-src-stage')
      const video = document.querySelector('.monitor-src')
      return Math.abs(new DOMMatrix(getComputedStyle(video).transform).e + 150 * stage.clientHeight / 1080) < .02
    })
    const caption = page.locator('.monitor-live-caption')
    await caption.getByText('Surviving phrase', { exact: true }).waitFor()
    assert.equal(await caption.evaluate(element => element.style.left), '60%')
    assert.equal(await caption.evaluate(element => element.style.textAlign), 'right')
    await page.locator('.monitor-src').evaluate(video => { video.currentTime = 5.5 })
    await page.waitForFunction(() => document.querySelector('.monitor-live-caption')?.style.bottom === '50%')
    assert.equal(await caption.evaluate(element => element.style.left), '40%')
    assert.equal(await caption.evaluate(element => element.style.textAlign), 'center')
    await page.locator('.monitor-src').evaluate(video => { video.currentTime = 3 })
    await caption.waitFor({ state: 'detached' })

    const renderRequest = page.waitForRequest(request => new URL(request.url()).pathname.endsWith('/clips/0/render'))
    const render = page.getByRole('button', { name: 'RE-RENDER CLIP', exact: true })
    await render.click()
    assert.equal((await renderRequest).headers()['if-match'], '"saved-edit"')
    await page.getByText('This clip changed in another editor.', { exact: true }).waitFor()
    assert.equal(await render.isDisabled(), true)
  } finally {
    await browser.close()
  }
})
