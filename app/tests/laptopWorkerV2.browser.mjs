import assert from 'node:assert/strict'
import test from 'node:test'
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE || '/tmp/ideogen-ui-test/node_modules/playwright/index.mjs')
const ui=process.env.UI_URL || 'http://127.0.0.1:4176',api='http://127.0.0.1:8000',cid='analysis_collection_928f7302bcae4be9'
const root=new URL('../../artifacts/laptop_worker_v2/',import.meta.url).pathname
const zero=()=>Object.fromEntries(['QUEUED','LEASED','DISCOVERING','DOWNLOADING','UPLOADING','COMPLETE','USER_INTERACTION_REQUIRED'].map(k=>[k,0]))
test('connected acquisition, explicit full-run confirmation, progress and interaction states',async()=>{
 const browser=await chromium.launch({headless:true});try{
 const page=await browser.newPage({viewport:{width:1440,height:1050}}),errors=[],writes=[];let queued=false,interaction=false
 page.on('pageerror',e=>errors.push(e.message))
 await page.route('**/api/**',async route=>{
  const req=route.request(),u=new URL(req.url())
  if(u.pathname.endsWith('/worker-status'))return route.fulfill({json:{workers:[{worker_id:'fixture',name:"Mike’s laptop",connected:true,status:'CONNECTED'}],analysis:{status:'RUNNING',stage:'asr',queued:4,transcribed:23,analyzed:22,sources_ready:1,sources_total:32},counts:zero(),platform_counts:{youtube:{...zero(),QUEUED:queued?188:0},instagram:{...zero(),USER_INTERACTION_REQUIRED:interaction?1:0}},tasks:interaction?[{platform:'instagram',status:'USER_INTERACTION_REQUIRED'}]:[],preview:{need_download:189,discovery_tasks:1,already_cached:22,estimated_media_gb:null}}})
  if(req.method()!=='GET'){writes.push(u.pathname);assert(u.pathname.endsWith('/route-to-worker'));queued=true;return route.fulfill({json:{queued:189}})}
  if(u.pathname.startsWith('/api/video-intelligence/collections')){
   const r=await fetch(api+u.pathname+u.search);return route.fulfill({status:r.status,contentType:'application/json',body:await r.text()})
  }
  return route.fulfill({json:u.pathname==='/api/setup'?{needs_setup:false,onboarded:true}:{items:[],jobs:[],settings:{},queue:[]}})
 })
 await page.goto(ui+'/#video-intelligence/collections/'+cid)
 const acquisition=page.getByRole('complementary',{name:'Laptop acquisition'})
 await acquisition.getByText('Mike’s laptop · Connected').waitFor();await acquisition.getByText(/23 transcripts.*22 analyzed.*Sources 1 \/ 32 ready/).waitFor();assert.deepEqual(writes,[])
 await acquisition.getByRole('button',{name:'Send to laptop'}).click()
 const dialog=page.getByRole('dialog',{name:'Start full acquisition?'})
 await dialog.waitFor();assert.match(await dialog.innerText(),/189/);assert.match(await dialog.innerText(),/Unknown/);assert.deepEqual(writes,[])
 await page.screenshot({path:root+'full_acquisition_preview.png'})
 await page.keyboard.press('Escape');await dialog.waitFor({state:'hidden'});assert.deepEqual(writes,[])
 await acquisition.getByRole('button',{name:'Send to laptop'}).click();await dialog.getByRole('button',{name:'Start full acquisition'}).click()
 await acquisition.getByText('YouTube · Queued locally · 188').waitFor();assert.equal(writes.length,1)
 interaction=true;await acquisition.getByRole('button',{name:'Refresh',exact:true}).click();await acquisition.getByText('Instagram · User interaction required').waitFor()
 await page.screenshot({path:root+'worker_connected_progress.png',fullPage:true})
 await page.setViewportSize({width:390,height:900});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false)
 await page.screenshot({path:root+'worker_mobile.png',fullPage:true})
 assert.deepEqual(errors,[])
 }finally{await browser.close()}
})
