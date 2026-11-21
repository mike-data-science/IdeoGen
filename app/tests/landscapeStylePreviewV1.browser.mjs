import test from 'node:test'
import assert from 'node:assert/strict'
import {mkdir} from 'node:fs/promises'
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')

test('one landscape frame drives all cards/live preview; count survives style changes',async()=>{
 const browser=await chromium.launch({headless:true});const page=await browser.newPage({viewport:{width:1440,height:1000}});const writes=[];const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 await page.route('**/api/**',r=>{if(r.request().method()==='POST')writes.push(r.request().postDataJSON());return r.fulfill({contentType:'application/json',body:JSON.stringify(r.request().url().includes('style-profiles')?{profiles:[]}:[])})})
 try{
  await page.goto(`${process.env.UI_TEST_URL||'http://127.0.0.1:4176'}/#home`)
  await page.getByRole('heading',{name:'Magic Clips',exact:true}).click()
  await page.getByPlaceholder('Paste a video URL to get started...').fill('https://fixture/landscape')
  await page.getByRole('button',{name:'Create clips',exact:true}).click()
  await page.getByRole('button',{name:'Save & create',exact:true}).waitFor()
  await page.getByRole('button',{name:'Options',exact:true}).click();await page.getByLabel('Target clips').selectOption('4')
  await page.getByRole('button',{name:'Frame',exact:true}).click()
  await page.waitForFunction(()=>document.querySelector('.cs-media-viewport img')?.naturalWidth===1920)
  const images=await page.locator('.cs-style-mini img').evaluateAll(items=>items.map(i=>({src:i.src,width:i.naturalWidth,height:i.naturalHeight})))
  assert.equal(images.length,6);assert.equal(new Set(images.map(i=>i.src)).size,1)
  assert(images.every(i=>i.width/i.height===16/9))
  const live=page.locator('.cs-media-viewport')
  for(const [name,ratio] of [['IDEOGEN Clean',9/16],['IDEOGEN Square',1],['IDEOGEN Portrait',3/4]]){
   await page.getByRole('button',{name,exact:true}).click()
   const rect=await live.boundingBox();assert(Math.abs(rect.width/rect.height-ratio)<.002)
   const card=await page.getByRole('button',{name,exact:true}).locator('.cs-mini-region').boundingBox()
   assert(Math.abs(card.width/card.height-ratio)<.02)
   assert.equal(await live.locator('img').getAttribute('src'),await page.locator('.cs-style-mini img').first().getAttribute('src'))
  }
  await mkdir('artifacts/landscape_multiclip_v1',{recursive:true})
  await page.screenshot({path:'artifacts/landscape_multiclip_v1/creative_setup_landscape.png'})
  await page.getByRole('button',{name:'Save & create',exact:true}).click();await page.waitForTimeout(200)
  assert.equal(writes.length,1);assert.equal(writes[0].generation_config.target_clip_count,4)
  assert.deepEqual(errors,[])
 }finally{await browser.close()}
})
