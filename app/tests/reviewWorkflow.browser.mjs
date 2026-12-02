import test from 'node:test'
import assert from 'node:assert/strict'
import { chromium } from 'playwright'

test('review searches, exports, and seeks using saved cuts without media processing', async () => {
  const browser = await chromium.launch({ headless: true, channel: process.env.PLAYWRIGHT_CHANNEL || (process.platform === 'win32' ? 'msedge' : undefined) })
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
    const base = process.env.UI_TEST_URL || 'http://127.0.0.1:5173'
    const origin = new URL(base).origin
    // The workflow uses local UI and metadata. Block media and external fonts.
    await page.route('**/*', route => {
      const request = route.request()
      if (new URL(request.url()).origin !== origin) return route.abort()
      if (['media', 'image'].includes(request.resourceType())) return route.fulfill({ status: 204 })
      return route.continue()
    })
    const errors = [], backendRequests = []
    const pending=new Set()
    page.on('request',request=>pending.add(new URL(request.url()).pathname))
    page.on('requestfinished',request=>pending.delete(new URL(request.url()).pathname))
    page.on('requestfailed',request=>pending.delete(new URL(request.url()).pathname))
    page.on('pageerror', error => errors.push(error.message))
    page.on('request', request => { if (new URL(request.url()).pathname.startsWith('/api/')) backendRequests.push(request.url()) })
    try { await page.goto(`${base}/?demo=1#dashboard`, { waitUntil:'domcontentloaded' }) }
    catch(error) { throw new Error(`${error.message}\nPending resources: ${[...pending].slice(0,12).join(', ')}`) }
    await page.getByRole('complementary', { name:'Design preview mode' }).waitFor()
    // Replace only the in-memory fixture response; no request reaches a backend.
    await page.evaluate(() => {
      const original = window.fetch.bind(window)
      window.fetch = async (input, init) => {
        const response = await original(input, init)
        if (String(input).includes('/edit/context')) {
          const context = await response.json()
          context.words = [{ word:'Unsynced draft', start:0, end:1 }]
          context.rendered_review = { start:0, end:14, words:[
            { word:'Opening sentence is clear.', start:0, end:1 },
            { word:'Removed sentence is unnecessary.', start:6, end:7 },
            { word:'Payouf sentence has context.', start:11, end:12 },
          ] }
          context.edit_timeline = {
            duration_ms:8000,
            edit_decisions:{ retained_ranges_ms:[[0,4000],[10000,14000]] },
            caption_corrections:{ applied:[{ start:11, end:12, original:'Payouf sentence has context.', replacement:'Payoff sentence has context.' }] },
          }
          return new Response(JSON.stringify(context), { headers:{'Content-Type':'application/json'} })
        }
        return response
      }
    })
    await page.evaluate(() => { location.hash = '#project/demo-conversation/clip/0/review' })
    await page.getByRole('searchbox', { name:'Search transcript' }).waitFor()
    const transcript = page.locator('.review-transcript')
    assert.equal(await transcript.locator('.transcript-list > button').count(),2)
    await page.getByLabel('Show removed words').check()
    assert.equal(await transcript.locator('.transcript-list > button').count(),3)
    assert(await transcript.getByRole('button', { name:/Removed sentence/ }).isDisabled())
    await page.getByRole('searchbox', { name:'Search transcript' }).fill('payoff')
    assert.equal(await transcript.locator('.transcript-list > button').count(),1)
    // Keep video paused and record the precise requested seek, independent of
    // the bundled demo video's shorter duration/decoder timing.
    await page.evaluate(() => {
      const video = document.querySelector('.review-video-stage video,.cz-review-media video')
      video.play = () => Promise.resolve()
      Object.defineProperty(video, 'currentTime', { configurable:true, set(value) { window.requestedReviewSeek = value }, get() { return window.requestedReviewSeek || 0 } })
    })
    await transcript.getByRole('button', { name:/Payoff sentence/ }).click()
    assert.equal(await page.evaluate(() => window.requestedReviewSeek),5)
    const downloadPromise = page.waitForEvent('download')
    await page.getByRole('button', { name:'Save transcript' }).click()
    const download = await downloadPromise
    assert.equal(download.suggestedFilename(),'clip-transcript.txt')
    const stream = await download.createReadStream()
    let exported=''
    for await (const chunk of stream) exported += chunk.toString('utf8')
    assert.match(exported,/\[00:05\] Payoff sentence has context/)
    assert(!exported.includes('Removed sentence'))
    const srtPromise=page.waitForEvent('download')
    await page.getByRole('button',{name:'Download SRT'}).click()
    const srt=await srtPromise
    assert.equal(srt.suggestedFilename(),'clip-transcript.srt')
    let subtitles=''
    for await(const chunk of await srt.createReadStream())subtitles+=chunk.toString('utf8')
    assert.match(subtitles,/00:00:05,000 --> 00:00:06,000\nPayoff sentence has context/)
    assert(!subtitles.includes('Removed sentence'))
    assert(!subtitles.includes('Unsynced draft'))
    await page.getByRole('searchbox', { name:'Search transcript' }).fill('')
    for (const width of [390,768]) {
      await page.setViewportSize({ width, height:900 })
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),`overflow at ${width}px`)
    }
    assert.deepEqual(errors,[])
    assert.deepEqual(backendRequests,[])
  } finally { await browser.close() }
})
