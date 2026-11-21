import assert from 'node:assert/strict'
import fs from 'node:fs'
import {chromium} from '/tmp/ideogen-ui-test/node_modules/playwright/index.mjs'
const origin='http://127.0.0.1:8000',root='/api/video-intelligence/learning/calibration',out='artifacts/canonical_editing_timeline_v1/'
fs.mkdirSync(out,{recursive:true})
const queue=await(await fetch(origin+root+'/teaching?projection=regions')).json()
assert.equal(queue.projection_version,'review_projection_v7');assert.equal(queue.queue.length,12)
const browser=await chromium.launch({headless:true}),page=await browser.newPage({viewport:{width:1440,height:1050}})
const errors=[],calls=[],blocked=[]
page.on('pageerror',e=>errors.push(e.message))
await page.route('**/api/**',route=>{const r=route.request();if(!['GET','HEAD'].includes(r.method())){blocked.push(r.url());return route.abort()}calls.push(r.url());return route.continue()})
await page.goto(origin+'/#video-intelligence/review?mode=observations');await page.locator('.teach-question h2').waitFor({timeout:60000})
await page.getByRole('button',{name:/^Captions/}).click()
assert.match(await page.locator('.teach-question').innerText(),/One caption style/)
assert.match(await page.locator('.teach-question').innerText(),/sec unknown within this track/)
assert.equal(await page.getByRole('button',{name:/^Captions/}).count(),1)
await page.waitForFunction(()=>document.querySelector('video')?.readyState>=2)
await page.screenshot({path:out+'cris_caption_track.png'})
const startRequests=calls.length
await page.getByText('View evidence',{exact:true}).click();await page.getByText('Technical details',{exact:true}).click()
await page.getByRole('button',{name:'Load original detector evidence',exact:true}).click()
await page.waitForFunction(()=>document.querySelectorAll('.teach-why pre').length===2)
assert.equal(calls.slice(startRequests).filter(u=>u.includes('/references/')&&!u.includes('/media')).length,1)
await page.getByText('View evidence',{exact:true}).click()
await page.getByText('Choose video',{exact:true}).click();await page.getByRole('button',{name:/Bobby Green/}).click()
await page.locator('.teach-layout-strip button').filter({hasText:'Top / bottom'}).first().click()
assert.match(await page.locator('.teach-question h2').innerText(),/Top and bottom split/)
assert.match(await page.locator('.teach-question').innerText(),/Top: Visual origin unknown/)
assert.match(await page.locator('.teach-question').innerText(),/Bottom: Visual origin unknown/)
const bobby=await(await fetch(origin+root+'/references/reference_534fd99cbeda52?projection=regions')).json()
const split=bobby.layout_timeline.find(r=>r.layout_state==='TOP_BOTTOM_SPLIT')
await page.waitForFunction(time=>Math.abs(document.querySelector('video').currentTime-time)<.15,split.start_ms/1000)
await page.waitForFunction(()=>document.querySelector('video')?.readyState>=2&&!document.querySelector('video')?.seeking)
await page.locator('video').evaluate(async video=>{video.currentTime=11.62;await new Promise(resolve=>video.addEventListener('seeked',resolve,{once:true}))})
await page.screenshot({path:out+'bobby_split_timeline.png'})
await page.getByText('Choose video',{exact:true}).click();await page.getByRole('button',{name:/Mark Sanchez/}).click()
await page.getByRole('button',{name:/^Graphics \/ callouts/}).click()
assert.match(await page.locator('.teach-question h2').innerText(),/ownership uncertain/)
await page.screenshot({path:out+'mark_text_ownership.png'})
const overflow=[]
for(const width of [1920,1440,1024,390]){
 await page.setViewportSize({width,height:width===390?844:1050})
 overflow.push({width,overflow:await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1)})
 if(width===390){await page.locator('.teach-question').scrollIntoViewIfNeeded();await page.screenshot({path:out+'mobile.png'})}
}
const baseline=calls.filter(u=>u.includes('/teaching?')).length
await page.waitForTimeout(1000)
assert.equal(calls.filter(u=>u.includes('/teaching?')).length,baseline)
assert.ok(overflow.every(v=>!v.overflow));assert.equal(errors.length,0)
assert.equal(blocked.filter(u=>u.endsWith('/reviews')).length,0)
fs.writeFileSync(out+'browser_validation.json',JSON.stringify({queue:12,errors,overflow,review_submissions:0,lazy_evidence_requests:1,queue_requests:baseline,detail_requests:calls.filter(u=>u.includes('/references/')&&!u.includes('/media')).length,loop:false,blocked_unrelated_writes:blocked.length},null,2))
await browser.close()
