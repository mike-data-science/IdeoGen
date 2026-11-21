import test from 'node:test'
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
import {readFile} from 'node:fs/promises'

test('clipping choices remain local, use style captions, and save fast configuration once',async()=>{
 const browser=await chromium.launch({headless:true});const page=await browser.newPage({viewport:{width:1440,height:1000}});const requests=[];const errors=[]
 page.on('pageerror',error=>errors.push(error.message))
 await page.route('**/api/**',route=>{requests.push({method:route.request().method(),url:route.request().url(),body:route.request().postDataJSON()});return route.fulfill({contentType:'application/json',body:JSON.stringify(route.request().url().includes('style-profiles')?{profiles:[]}:[])})})
 try{
  await page.goto(`${process.env.UI_TEST_URL||'http://127.0.0.1:4176'}/#home`)
  await page.getByRole('heading',{name:'Magic Clips',exact:true}).click()
  await page.getByPlaceholder('Paste a video URL to get started...').fill('https://example.test/cached-source')
  await page.getByRole('button',{name:'Create clips',exact:true}).click()
  await page.getByRole('button',{name:'Save & create',exact:true}).waitFor()
  await page.getByRole('button',{name:'Frame',exact:true}).click()
  assert.equal(await page.locator('.cs-clipping-gallery > button').count(),6)
  await page.getByRole('button',{name:'Adjust crop'}).click()
  assert.equal(await page.getByRole('button',{name:'Confirm crop'}).isDisabled(),true)
  await page.keyboard.press('Escape')
  assert.equal(await page.getByRole('dialog').count(),0)
  for(const name of ['IDEOGEN Clean','IDEOGEN Square','IDEOGEN Portrait','Podcast Focus','Split B-roll','Educational']){await page.getByRole('button',{name,exact:true}).click();assert.equal(await page.getByRole('button',{name,exact:true}).getAttribute('aria-pressed'),'true')}
  await page.getByRole('button',{name:'Style',exact:true}).click()
  assert.equal(await page.locator('.cs-caption-card.selected > strong').textContent(),'Documentary')
  assert.equal(requests.filter(r=>r.method==='POST').length,0)
  assert.equal(requests.filter(r=>r.url.includes('style-profiles')).length,1)
  await page.getByRole('button',{name:'Save & create',exact:true}).click()
  await page.waitForFunction(()=>document.body.textContent.includes('Could not')||!document.body.textContent.includes('Saving…'))
  const writes=requests.filter(r=>r.method==='POST');assert.equal(writes.length,1)
  assert.equal(writes[0].body.generation_config.layout.clipping_style,'educational')
  assert.equal(writes[0].body.generation_config.layout.clip_style_preset_id,'educational')
  assert.equal(writes[0].body.generation_config.layout.render_profile,'fast')
  assert.equal(writes[0].body.generation_config.captions.preset_id,'documentary')
  assert.deepEqual(errors,[])
 }finally{await browser.close()}
})

test('cached URL evidence is handed to generation once, without downloads or request loops',async()=>{
 const browser=await chromium.launch({headless:true});const page=await browser.newPage();const requests=[]
 const source='https://fixture.test/cached-source'
 const video=await readFile(new URL('../../artifacts/crop_gallery_v1/source_preview.mp4',import.meta.url))
 await page.route('**/media/**',r=>r.fulfill({contentType:'video/mp4',body:video}))
 await page.route('**/api/**',r=>{
  const req=r.request();requests.push({url:req.url(),method:req.method(),body:req.postDataJSON()})
  const path=new URL(req.url()).pathname
  const body=path==='/api/jobs'&&req.method()==='GET'?[{id:'cached_fixture',source,ingested:true}]
   :path==='/api/jobs/cached_fixture/results'?{cached_source_available:true,ingest:{media_path:'/home/fixture/.ideogen/jobs/cached_fixture/media.mkv'}}
   :path.includes('style-profiles')?{profiles:[]}:{ok:true,job_id:'new_fixture'}
  return r.fulfill({contentType:'application/json',body:JSON.stringify(body)})
 })
 try{
  await page.goto(`${process.env.UI_TEST_URL||'http://127.0.0.1:4176'}/#home`)
  await page.getByRole('heading',{name:'Magic Clips',exact:true}).click()
  await page.getByPlaceholder('Paste a video URL to get started...').fill(source)
  await page.getByRole('button',{name:'Create clips',exact:true}).click()
  await page.waitForFunction(()=>document.querySelector('.cs-media-viewport .cs-crop-result img')?.src.startsWith('data:image/jpeg'))
  const count=requests.length
  await page.getByRole('button',{name:'Frame',exact:true}).click()
  await page.getByRole('button',{name:'IDEOGEN Square',exact:true}).click()
  await page.waitForTimeout(500);assert.equal(requests.length,count)
  await page.getByRole('button',{name:'Save & create',exact:true}).click()
  await page.waitForTimeout(200)
  const writes=requests.filter(r=>r.method==='POST');assert.equal(writes.length,1)
  assert.equal(writes[0].body.generation_config.user_overrides.cached_source_job_id,'cached_fixture')
  assert.equal(writes[0].body.generation_config.layout.clip_style_preset_id,'ideogen_square')
  assert.equal(requests.filter(r=>r.url.includes('/results')).length,1)
 }finally{await browser.close()}
})
