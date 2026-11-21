import assert from 'node:assert/strict'
import fs from 'node:fs'
import {chromium} from '/tmp/ideogen-ui-test/node_modules/playwright/index.mjs'
const origin='http://127.0.0.1:8000',api='/api/video-intelligence/learning/calibration',out='artifacts/motion_sound_design_intelligence_v1/'
const queue=await(await fetch(origin+api+'/teaching?projection=regions')).json();assert.equal(queue.queue.length,12)
const cases=JSON.parse(fs.readFileSync(out+'motion_cases.json','utf8'))
const browser=await chromium.launch({headless:true}),page=await browser.newPage({viewport:{width:1440,height:1100}}),errors=[],writes=[],calls=[]
page.on('pageerror',e=>errors.push(e.message));await page.route('**/api/**',route=>{const r=route.request();calls.push(r.url());if(!['GET','HEAD'].includes(r.method())){writes.push(r.url());return route.abort()}return route.continue()})
await page.goto(origin+'/#video-intelligence/review?mode=observations');await page.locator('.teach-question h2').waitFor({timeout:60000})
if(await page.getByLabel('What should we call you?').isVisible()){await page.getByLabel('What should we call you?').fill('Read-only validation');await page.getByRole('button',{name:'Start reviewing',exact:true}).click()}
async function choose(name){await page.getByText('Choose video',{exact:true}).click();await page.locator('.teach-video-menu button').filter({hasText:cases[name].title}).click();await page.waitForFunction(()=>document.querySelector('video')?.readyState>=2)}
async function beatAt(time){await page.getByText('All detections',{exact:true}).click();await page.locator('.teach-all button').filter({hasText:time}).filter({hasText:'An editorial beat'}).click();await page.getByText('All detections',{exact:true}).click()}
await choose('dc_9');await beatAt('00:26');assert.match(await page.locator('.teach-question').innerText(),/Cut · Zoom in/)
await page.locator('.teach-play').click();await page.waitForFunction(()=>!document.querySelector('video').paused);await page.locator('.teach-play').click();await page.locator('video').evaluate(async v=>{v.pause();v.currentTime=27;await new Promise(r=>v.addEventListener('seeked',r,{once:true}))});await page.screenshot({path:out+'cut_zoom_beat.png'})
await choose('dc_7');await page.getByRole('button',{name:/^Audio/}).click();assert.match(await page.locator('.teach-question').innerText(),/Click/);await page.screenshot({path:out+'audio_click_candidate.png'})
await page.setViewportSize({width:390,height:844});await page.locator('.teach-question').scrollIntoViewIfNeeded();assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false);await page.screenshot({path:out+'mobile_beat.png'})
assert.equal(errors.length,0);assert.equal(writes.filter(u=>u.endsWith('/reviews')).length,0)
fs.writeFileSync(out+'browser_validation.json',JSON.stringify({queue:12,errors,blocked_writes:writes,review_submissions:0,request_count:calls.length,video_seek_play:true,mobile_overflow:false},null,2));await browser.close()
