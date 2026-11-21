import assert from 'node:assert/strict'
import fs from 'node:fs'
import {chromium} from '/tmp/ideogen-ui-test/node_modules/playwright/index.mjs'
const origin='http://127.0.0.1:8000',api='/api/video-intelligence/learning/calibration',out='artifacts/temporal_coherence_visual_identity_v2/'
const queue=await(await fetch(origin+api+'/teaching?projection=regions')).json();assert.equal(queue.queue.length,12)
const browser=await chromium.launch({headless:true}),page=await browser.newPage({viewport:{width:1440,height:1100}})
const writes=[],errors=[],calls=[];page.on('pageerror',e=>errors.push(e.message))
await page.route('**/api/**',route=>{const req=route.request();calls.push(req.url());if(!['GET','HEAD'].includes(req.method())){writes.push(req.url());return route.abort()}return route.continue()})
await page.goto(origin+'/#video-intelligence/review?mode=observations');await page.locator('.teach-question h2').waitFor({timeout:60000})
const name=page.getByLabel('What should we call you?');if(await name.isVisible()){await name.fill('Local visual inspection');await page.getByRole('button',{name:'Start reviewing',exact:true}).click()}
async function choose(pattern){await page.getByText('Choose video',{exact:true}).click();await page.getByRole('button',{name:pattern}).click();await page.waitForFunction(()=>document.querySelector('video')?.readyState>=2)}
await choose(/The Baltimore Ravens/);await page.getByRole('button',{name:/B-roll \/ inserted visuals/}).click();await page.waitForFunction(()=>document.querySelector('.teach-time')?.textContent.includes('4.0 sec'))
assert.ok((await page.locator('.teach-time').innerText()).includes('00:08 — 00:12'))
await page.locator('.teach-play').click();await page.waitForFunction(()=>!document.querySelector('video').paused);await page.locator('.teach-play').click()
await page.locator('video').evaluate(async v=>{v.pause();v.currentTime=9;await new Promise(r=>v.addEventListener('seeked',r,{once:true}))});await page.screenshot({path:out+'baltimore_broll_review.png'})
await page.getByRole('button',{name:/^Captions/}).click();await page.screenshot({path:out+'caption_track_review.png'})
await choose(/Bobby Green/);await page.getByRole('button',{name:/^Layout/}).click()
for(let i=0;i<8;i++){if((await page.locator('.teach-time').innerText()).includes('13.0 sec'))break;await page.getByRole('button',{name:'Next observation →',exact:true}).click()}
assert.ok((await page.locator('.teach-time').innerText()).includes('13.0 sec'))
await page.locator('video').evaluate(async v=>{v.pause();v.currentTime=10;await new Promise(r=>v.addEventListener('seeked',r,{once:true}))});await page.screenshot({path:out+'bobby_split_review.png'})
await choose(/Khloe|Lamar/);await page.getByRole('button',{name:/^End card/}).click();await page.locator('video').evaluate(async v=>{v.pause();v.currentTime=42;await new Promise(r=>v.addEventListener('seeked',r,{once:true}))});await page.screenshot({path:out+'khloe_endcard_review.png'})
const overflow=[];for(const width of [1920,1440,1024,390]){await page.setViewportSize({width,height:width===390?844:1100});await page.locator('.teach-question').scrollIntoViewIfNeeded();overflow.push(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1));if(width===390)await page.screenshot({path:out+'mobile_review.png'})}
assert.ok(overflow.every(x=>!x));assert.equal(errors.length,0);assert.equal(writes.filter(u=>u.endsWith('/reviews')).length,0)
fs.writeFileSync(out+'browser_validation.json',JSON.stringify({references:12,errors,writes,overflow,request_count:calls.length,review_submissions:0,seek_play:true},null,2));await browser.close()
