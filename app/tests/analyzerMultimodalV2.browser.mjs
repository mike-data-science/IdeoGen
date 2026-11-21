import test from 'node:test'
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'/tmp/ideogen-ui-test/node_modules/playwright/index.mjs')
const ui=process.env.UI_TEST_URL||'http://127.0.0.1:4181',cid='analysis_collection_928f7302bcae4be9',id='collection_item_36e5513bcb3b2d',base='/api/video-intelligence/collections/'+cid
const out='/data/IDEOGEN/artifacts/analyzer_multimodal_v2/'
const detail=JSON.parse(await readFile(out+'inspector_snapshot.json','utf8'))
let browser
test.before(async()=>{browser=await chromium.launch({headless:true})});test.after(()=>browser.close())
test('real cached multimodal inspector: one detail request, nine tracks, seek, tabs, keyboard and mobile',async()=>{
 const page=await browser.newPage({viewport:{width:1440,height:1100}}),counts={},writes=[],errors=[]
 page.on('pageerror',e=>errors.push(e.message));page.setDefaultTimeout(15000)
 await page.route('**/api/**',async route=>{
  const request=route.request(),url=new URL(request.url());counts[url.pathname]=(counts[url.pathname]||0)+1
  if(request.method()!=='GET'){writes.push(url.pathname);return route.abort()}
  if(url.pathname===base+'/items/'+id+'/evidence')return route.fulfill({json:detail})
  if(url.pathname.endsWith('/media'))return route.abort()
  if(url.pathname.startsWith('/api/video-intelligence/')){
   const response=await fetch('http://127.0.0.1:8000'+url.pathname+url.search)
   return route.fulfill({status:response.status,contentType:'application/json',body:await response.text()})
  }
  return route.fulfill({json:{items:[],jobs:[],settings:{},connected:false}})
 })
 await page.goto(ui+'/#video-intelligence/collections/'+cid+'?view=references&item='+id)
 const dialog=page.getByRole('dialog',{name:detail.item.title})
 await dialog.getByRole('tab',{name:'Reverse engineering',exact:true}).waitFor()
 await dialog.getByRole('tab',{name:'Reverse engineering',exact:true}).click()
 await dialog.getByRole('tabpanel').getByText('Keep source',{exact:true}).first().waitFor()
 assert.equal(await dialog.locator('.vic-timeline-row').count(),9)
 await page.screenshot({path:out+'inspector_reverse.png',fullPage:true})
 const caption=dialog.getByRole('button',{name:/^Captions:/}).first();await caption.click()
 assert.equal(await dialog.locator('.vic-detail-content').count(),1)
 await dialog.getByRole('tab',{name:'Audio',exact:true}).click()
 await dialog.getByRole('tabpanel').getByText('Music',{exact:true}).first().waitFor()
 await page.screenshot({path:out+'inspector_audio.png',fullPage:true})
 await dialog.getByRole('tab',{name:'B-roll',exact:true}).click()
 await page.screenshot({path:out+'inspector_broll.png',fullPage:true})
 await dialog.getByRole('tab',{name:'Motion',exact:true}).focus();await page.keyboard.press('ArrowRight')
 assert.equal(await dialog.getByRole('tab',{name:'B-roll',exact:true}).getAttribute('aria-selected'),'true')
 for(const width of [1920,1440,1024,390]){
  await page.setViewportSize({width,height:1100})
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false)
 }
 await page.screenshot({path:out+'inspector_mobile.png',fullPage:true})
 const before=counts[base+'/items/'+id+'/evidence'];await page.waitForTimeout(5500)
 assert.equal(before,1);assert.equal(counts[base+'/items/'+id+'/evidence'],1)
 assert.deepEqual(writes,[]);assert.deepEqual(errors,[])
 console.log('One cached detail read; nine tracks; no analysis/write requests.')
 await page.close()
})
