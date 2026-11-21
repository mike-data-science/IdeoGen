import test from 'node:test'
import assert from 'node:assert/strict'
import {mkdir} from 'node:fs/promises'
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
const root=new URL('../../',import.meta.url).pathname
const artifacts=root+'artifacts/crop_gallery_v1/'

test('original-frame crop geometry, dragging, gallery and manual choices persist without repeated requests',async()=>{
 const browser=await chromium.launch({headless:true});const page=await browser.newPage({viewport:{width:1440,height:1000}});const requests=[],errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 await page.route('**/api/**',route=>{requests.push({method:route.request().method(),url:route.request().url(),body:route.request().postData()});return route.fulfill({contentType:'application/json',body:JSON.stringify(route.request().url().includes('style-profiles')?{profiles:[]}:[])})})
 try{
  await mkdir(artifacts,{recursive:true});await page.goto(`${process.env.UI_TEST_URL||'http://127.0.0.1:4176'}/#home`)
  await page.getByRole('heading',{name:'Magic Clips',exact:true}).click();await page.getByRole('button',{name:'Upload file',exact:true}).click()
  await page.locator('input[type=file][accept="video/*"]').setInputFiles(artifacts+'source_preview.mp4')
  await page.getByRole('button',{name:'Save & create',exact:true}).waitFor();await page.waitForFunction(()=>document.querySelector('.cs-media-viewport .cs-crop-result img')?.src.startsWith('data:image/jpeg'))
  assert.equal(await page.locator('.cs-caption-card').count(),12)
  await page.screenshot({path:artifacts+'caption_gallery.png'})
  await page.getByLabel('Caption font',{exact:true}).selectOption('Anton')
  await page.getByRole('button',{name:'Creator',exact:true}).click();assert.equal(await page.getByLabel('Caption font',{exact:true}).inputValue(),'Anton')
  await page.getByRole('button',{name:'Brand',exact:true}).click();await page.locator('input[type=file][accept="image/*"]').setInputFiles(artifacts+'ideogen_logo.png')
  await page.locator('.cs-logo img').waitFor();await page.getByRole('button',{name:'Frame',exact:true}).click()
  assert.equal(await page.locator('.cs-clipping-gallery>button').count(),6)
  for(const [name,id] of [['IDEOGEN Clean','ideogen_clean'],['IDEOGEN Square','ideogen_square'],['IDEOGEN Portrait','ideogen_portrait'],['Podcast Focus','podcast_focus'],['Split B-roll','split_broll'],['Educational','educational']]){
   await page.getByRole('button',{name,exact:true}).click();assert.equal(await page.getByRole('button',{name,exact:true}).getAttribute('aria-pressed'),'true');await page.waitForTimeout(250);await page.screenshot({path:artifacts+`style_${id}.png`})
  }
  assert.equal(await page.getByRole('button',{name:'Contain',exact:true}).count(),0)
  assert.equal(await page.getByRole('button',{name:'Cover',exact:true}).count(),0)
  assert.equal(await page.getByText('Source crop',{exact:true}).count(),0)
  let original
  for(const [name,w] of [['9:16',.31640625],['1:1',.5625],['3:4',.421875],['4:3',.75],['16:9',1]]){
   await page.locator('.cs-ratio-grid').getByRole('button',{name,exact:true}).click()
   await page.getByRole('button',{name:'Adjust crop',exact:true}).click()
   const dialog=page.getByRole('dialog',{name:'Adjust crop'});await dialog.waitFor()
   await page.waitForFunction(()=>document.querySelector('.cs-crop-stage video')?.readyState>=2)
   const frame=await page.locator('.cs-crop-stage video').boundingBox();const crop=await page.locator('.cs-crop-rectangle').boundingBox()
   if(original)assert.deepEqual(frame,original);else original=frame
   assert(Math.abs(crop.width/frame.width-w)<.003);assert(Math.abs(crop.height/frame.height-1)<.003)
   assert(Math.abs((crop.x-frame.x)/frame.width-(1-w)/2)<.003)
   assert.equal(await dialog.getByRole('button',{name:'Free',exact:true}).count(),0)
   await page.keyboard.press('Escape')
  }
  await page.locator('.cs-ratio-grid').getByRole('button',{name:'1:1',exact:true}).click()
  await page.getByRole('button',{name:'Adjust crop',exact:true}).click()
  const dialog=page.getByRole('dialog',{name:'Adjust crop'})
  await dialog.waitFor();await page.locator('.cs-crop-rectangle').focus();await page.keyboard.press('ArrowRight')
  assert((await page.locator('.cs-crop-rectangle').boundingBox()).x>original.x+original.width*.21875)
  await dialog.getByRole('button',{name:'Reset',exact:true}).click()
  const handle=page.getByRole('button',{name:'Resize crop se',exact:true});let r=await handle.boundingBox()
  await page.mouse.move(r.x+r.width/2,r.y+r.height/2);await page.mouse.down();await page.mouse.move(r.x-50,r.y-50);await page.mouse.up()
  const resized=await page.locator('.cs-crop-rectangle').boundingBox();assert(resized.width<original.width*.5625);assert(Math.abs(resized.width/resized.height-1)<.01)
  await dialog.getByRole('button',{name:'Reset',exact:true}).click()
  r=await page.locator('.cs-crop-rectangle').boundingBox();await page.mouse.move(r.x+r.width/2,r.y+r.height/2);await page.mouse.down();await page.mouse.move(r.x+r.width/2+30,r.y+r.height/2);await page.mouse.up()
  const moved=await page.locator('.cs-crop-rectangle').boundingBox();assert(moved.x>r.x+20)
  await dialog.getByRole('button',{name:'Confirm crop'}).click()
  await page.getByRole('button',{name:'Adjust crop'}).click();assert(Math.abs((await page.locator('.cs-crop-rectangle').boundingBox()).x-moved.x)<.1);await page.keyboard.press('Escape')
  await page.getByRole('button',{name:'Educational',exact:true}).click()
  await page.screenshot({path:'/tmp/creative-format-square.png'})
  assert.equal(await page.locator('.cs-logo img').count(),1)
  await page.getByRole('button',{name:'Style',exact:true}).click();assert.equal(await page.getByLabel('Caption font',{exact:true}).inputValue(),'Anton');assert.equal(await page.locator('.cs-caption-card.selected > strong').textContent(),'Creator')
  const count=requests.length;await page.waitForTimeout(1500);assert.equal(requests.length,count)
  await page.getByRole('button',{name:'Save & create',exact:true}).click();await page.waitForTimeout(200)
  const writes=requests.filter(r=>r.method==='POST');assert.equal(writes.length,1)
  const match=writes[0].body.match(/name="generation_config"\r\n\r\n([^\r]+)\r\n/);assert(match)
  const cfg=JSON.parse(match[1]);assert.equal(cfg.source_crop.preset,'1:1');assert(cfg.source_crop.x>.21875);assert.equal(cfg.source_crop.y,0);assert.equal(cfg.source_crop.width,.5625);assert.equal(cfg.source_crop.height,1);assert.equal(cfg.user_overrides.manual_choices.crop,true)
  assert.equal(cfg.layout.frame_aspect_ratio,'1:1');assert.equal(cfg.layout.fit_mode,'contain');assert.equal(cfg.captions.preset_id,'creator');assert.equal(cfg.user_overrides.caption_settings.font,'Anton');assert.equal(cfg.user_overrides.logo.enabled,true)
  // Upload sends JSON configuration inside multipart rather than the URL-job body.
  assert.deepEqual(errors,[])
 }finally{await browser.close()}
})
