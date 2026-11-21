import assert from 'node:assert/strict'
import fs from 'node:fs'
import {chromium} from '/tmp/ideogen-ui-test/node_modules/playwright/index.mjs'
const origin='http://127.0.0.1:8000',root='/api/video-intelligence/learning/calibration',out='artifacts/media_fingerprint_temporal_fusion_v1/'
fs.mkdirSync(out,{recursive:true})
const queue=await(await fetch(origin+root+'/teaching?projection=regions')).json();assert.equal(queue.queue.length,12)
const browser=await chromium.launch({headless:true});const page=await browser.newPage({viewport:{width:1440,height:1100}})
const errors=[],calls=[],writes=[];page.on('pageerror',e=>errors.push(e.message))
await page.route('**/api/**',route=>{const r=route.request();calls.push(r.url());if(!['GET','HEAD'].includes(r.method())){writes.push(r.url());return route.abort()}return route.continue()})
await page.goto(origin+'/#video-intelligence/review?mode=observations');await page.locator('.teach-question h2').waitFor({timeout:60000})
await page.waitForFunction(()=>document.querySelector('video')?.readyState>=2)
await page.getByLabel('What should we call you?').fill('Local review preview');await page.getByRole('button',{name:'Start reviewing',exact:true}).click();await page.screenshot({path:out+'review_projection.png'})
await page.getByText('Choose video',{exact:true}).click();await page.getByRole('button',{name:/The Baltimore Ravens/}).click()
await page.getByRole('button',{name:/B-roll \/ inserted visuals/}).click();await page.locator('.teach-question').scrollIntoViewIfNeeded()
await page.waitForFunction(()=>document.querySelector('.teach-time')?.textContent.includes('4.0 sec'))
assert.ok((await page.locator('.teach-time').innerText()).includes('00:08 — 00:12'))
await page.locator('.teach-play').click();await page.waitForFunction(()=>!document.querySelector('video').paused);await page.locator('.teach-play').click()
await page.locator('video').evaluate(async v=>{v.pause();v.currentTime=9;await new Promise(resolve=>v.addEventListener('seeked',resolve,{once:true}))});await page.screenshot({path:out+'baltimore_broll_region.png'})
await page.getByRole('button',{name:/^Captions/}).click();assert.ok((await page.locator('.teach-question').innerText()).includes('text observations combined'))
await page.screenshot({path:out+'caption_style_track.png'})
const before=calls.length;await page.getByText('View evidence',{exact:true}).click();await page.getByText('Technical details',{exact:true}).click()
await page.getByRole('button',{name:'Load original detector evidence',exact:true}).click();await page.waitForFunction(()=>document.querySelectorAll('.teach-why pre').length===2)
assert.equal(calls.slice(before).filter(u=>u.includes('/references/')&&!u.includes('/media')).length,1)
await page.getByText('View evidence',{exact:true}).click()
await page.getByText('Choose video',{exact:true}).click();await page.getByRole('button',{name:/Bobby Green/}).click();await page.getByRole('button',{name:/^Layout/}).click();await page.waitForFunction(()=>document.querySelector('video')?.readyState>=2);await page.screenshot({path:out+'bobby_layout_regions.png'})
const overflow=[]
for(const width of [1920,1440,1024,390]){await page.setViewportSize({width,height:width===390?844:1100});await page.locator('.teach-question').scrollIntoViewIfNeeded();overflow.push(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1));if(width===390)await page.screenshot({path:out+'review_mobile.png'})}
fs.writeFileSync(out+'browser_requests_debug.json',JSON.stringify({writes,errors,overflow,calls},null,2));assert.ok(overflow.every(v=>!v));assert.equal(writes.filter(u=>u.endsWith('/reviews')).length,0);assert.equal(errors.length,0)
fs.writeFileSync(out+'browser_validation.json',JSON.stringify({queue:12,writes,errors,overflow,request_count:calls.length,lazy_raw_evidence_requests:1,seek_and_play:true,viewports:[1920,1440,1024,390]},null,2));await browser.close()
