import test from 'node:test'
import assert from 'node:assert/strict'
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
test('curated styles, semantic placements, no caption dragging or target-count control',async()=>{
 const browser=await chromium.launch({headless:true})
 const page=await browser.newPage({viewport:{width:1440,height:1050}})
 const errors=[],requests=[]
 page.on('pageerror',e=>errors.push(e.message))
 await page.route('**/api/**',route=>{
  requests.push(route.request().method()+':'+route.request().url())
  const body=route.request().url().includes('style-profiles')?{profiles:[]}:[]
  return route.fulfill({contentType:'application/json',body:JSON.stringify(body)})
 })
 try{
  await page.goto((process.env.UI_TEST_URL||'http://127.0.0.1:4176')+'/#home')
  await page.getByRole('heading',{name:'Magic Clips',exact:true}).click()
  await page.getByPlaceholder('Paste a video URL to get started...').fill('https://example.test/cached')
  await page.getByRole('button',{name:'Create clips',exact:true}).click()
  await page.getByRole('button',{name:'Save & create',exact:true}).waitFor()
  for(const [style,placement,file] of [['IDEOGEN Clean','near_end','clean_setup'],['IDEOGEN Square','end','square_end_setup'],['IDEOGEN Portrait','near_end','portrait_near_end_setup']]){
   await page.getByRole('button',{name:'Frame',exact:true}).click()
   assert.equal(await page.getByRole('button',{name:'Split B-roll',exact:true}).count(),0)
   assert.equal(await page.locator('.cs-clipping-gallery > button').count(),5)
   await page.getByRole('button',{name:style,exact:true}).click()
   assert.equal(await page.getByLabel('Layout behavior').inputValue(),'automatic')
   await page.getByRole('button',{name:'Style',exact:true}).click()
   assert.equal(await page.getByLabel('Caption position').inputValue(),placement)
   await page.waitForTimeout(250)
   const cap=await page.locator('.cs-captions').boundingBox()
   const media=await page.locator('.cs-media-viewport').boundingBox()
   if(placement==='end')assert(cap.y>media.y+media.height,JSON.stringify({cap,media,position:await page.locator('.cs-captions').evaluate(el=>el.style.top)}))
   else assert(cap.y+cap.height<=media.y+media.height+1)
   await page.screenshot({path:`artifacts/dynamic_layout_mvp_v1/${file}.png`})
  }
  const before=await page.locator('.cs-captions').evaluate(el=>[el.style.left,el.style.top])
  const bounds=await page.locator('.cs-captions').boundingBox()
  await page.mouse.move(bounds.x+bounds.width/2,bounds.y+bounds.height/2);await page.mouse.down();await page.mouse.move(bounds.x+10,bounds.y-100);await page.mouse.up()
  assert.deepEqual(await page.locator('.cs-captions').evaluate(el=>[el.style.left,el.style.top]),before)
  await page.getByRole('button',{name:'Options',exact:true}).click()
  assert.equal(await page.getByLabel('Target clips').count(),0)
  await page.getByRole('button',{name:'Brand',exact:true}).click()
  for(const axis of ['vertical','horizontal'])for(const value of ['start','center','end'])await page.getByLabel('Logo '+axis).selectOption(value)
  assert.equal(await page.getByRole('slider',{name:'Logo size',exact:true}).getAttribute('max'),'2')
  assert.deepEqual(errors,[])
  assert.equal(requests.filter(r=>r.includes('style-profiles')).length,1)
  assert.equal(requests.filter(r=>r.startsWith('POST')).length,0)
 }finally{await browser.close()}
})
