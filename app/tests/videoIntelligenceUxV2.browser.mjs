import test from 'node:test'
import assert from 'node:assert/strict'
import {readFile,writeFile} from 'node:fs/promises'
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
const cid='analysis_collection_928f7302bcae4be9',gold='analysis_collection_675c648e2a4041ba'
const root='/data/IDEOGEN/artifacts/video_intelligence_ux_v2/',ui='http://127.0.0.1:4175',api='http://127.0.0.1:8714'
async function pageFor(browser,allowMockWrites=false){
 const page=await browser.newPage({viewport:{width:1440,height:1000}}),counts={},errors=[],writes=[]
 page.on('pageerror',e=>errors.push(e.message));page.setDefaultTimeout(15000)
 await page.route('**/api/**',async route=>{
  const req=route.request(),url=new URL(req.url());counts[url.pathname+url.search]=(counts[url.pathname+url.search]||0)+1
  if(req.method()!=='GET'){
   assert(allowMockWrites,'Real collection validation is read-only');writes.push({path:url.pathname,body:req.postDataJSON()})
   const collection=await (await fetch(api+'/api/video-intelligence/collections/'+cid)).json()
   if(url.pathname.endsWith('/preview'))return route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({preview:collection.preview})})
   return route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({...collection,collection_id:'fixture_new_collection',status:'DRAFT'})})
  }
  if(url.pathname.startsWith('/api/video-intelligence/collections')){
   let path=url.pathname.replace('fixture_new_collection',cid)
   const headers=req.headers().range?{Range:req.headers().range}:undefined
   const response=await fetch(api+path+url.search,{headers})
   return route.fulfill({status:response.status,headers:Object.fromEntries(response.headers.entries()),body:Buffer.from(await response.arrayBuffer())})
  }
  return route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(url.pathname==='/api/setup'?{needs_setup:false,onboarded:true}:{items:[],jobs:[],settings:{},queue:[]})})
 })
 return {page,counts,errors,writes}
}
test('real visual collection tabs, navigation, lazy evidence, unknown states and responsive layout',async()=>{
 const browser=await chromium.launch({headless:true});test.after(()=>browser.close())
 const {page,counts,errors,writes}=await pageFor(browser)
 await page.goto(ui+'/#video-intelligence/analyze');await page.getByRole('heading',{name:'Analyze creators and collections',exact:true}).waitFor()
 assert.equal(await page.locator('form:visible').count(),0)
 const contrast=await page.getByRole('button',{name:'New collection',exact:true}).first().evaluate(el=>{const s=getComputedStyle(el),luma=c=>{const rgb=c.match(/\d+/g).slice(0,3).map(Number).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722};const a=luma(s.color),b=luma(s.backgroundColor);return(Math.max(a,b)+.05)/(Math.min(a,b)+.05)});assert(contrast>=4.5)
 await page.getByRole('link',{name:'Open collection: Double Coverage',exact:true}).click()
 await page.getByRole('heading',{name:'Double Coverage',exact:true}).waitFor()
 const totals=await page.getByLabel('Collection totals').innerText();assert.match(totals,/211/);assert.match(totals,/32/);assert.match(totals,/179/)
 const collectionPath='/api/video-intelligence/collections/'+cid
 assert.equal(counts[collectionPath],1)
 const issues=page.locator('.vic-issues');assert.equal(await issues.getAttribute('open'),null)
 assert.equal(await page.locator('.vic-issues article:visible').count(),0)
 const screenshots=[['Overview','after_collection_overview'],['Sources','after_sources'],['References','after_references'],['Matches','after_matches'],['Insights','after_insights']]
 for(const [view,file]of screenshots){await page.getByRole('tab',{name:view,exact:true}).click();await page.waitForTimeout(700);assert(page.url().includes(view==='Overview'?'collections/'+cid:'view='+view.toLowerCase()));await page.screenshot({path:root+file+'.png',fullPage:true})}
 assert.equal(counts[collectionPath],1,'Collection status is not reloaded on tab switches')
 assert.match(await page.locator('.vic-insights').innerText(),/Unknown/)
 await page.getByRole('tab',{name:'Sources',exact:true}).click();await page.waitForTimeout(150)
 const source=page.getByRole('button',{name:/^Inspect source:/}).first();await source.click()
 const dialog=page.getByRole('dialog');await dialog.waitFor();await page.waitForTimeout(400)
 assert(page.url().includes('&item='));await page.screenshot({path:root+'after_source_detail.png'})
 await dialog.getByRole('button',{name:'Close detail',exact:true}).click();await dialog.waitFor({state:'hidden'})
 assert(page.url().includes('view=sources'))
 await page.getByRole('tab',{name:'References',exact:true}).click();await page.waitForTimeout(300)
 await page.getByRole('button',{name:/^Inspect reference: CLIX MADE HIS GREATEST/}).click()
 await page.getByRole('dialog').waitFor();await page.getByRole('tab',{name:'Transcript',exact:true}).click()
 await page.locator('.vic-event').first().waitFor()
 await page.screenshot({path:root+'after_reference_detail.png'})
 const evidencePath=collectionPath+'/items/collection_item_01b49e56027bc2/evidence',before=counts[evidencePath]
 for(const tab of ['Audio','Motion','B-roll','Source match','DNA','Transcript'])await page.getByRole('tab',{name:tab,exact:true}).click()
 assert.equal(counts[evidencePath],before,'Inspector tabs share one cached evidence response')
 const event=page.locator('.vic-event .vic-timecode').first();await event.click()
 await page.getByRole('button',{name:'Close detail',exact:true}).click();await page.getByRole('dialog').waitFor({state:'hidden'})
 await page.goForward();await page.getByRole('dialog').waitFor();assert.equal(counts[evidencePath],before)
 await page.reload();await page.getByRole('dialog').waitFor();await page.getByRole('tab',{name:'Transcript',exact:true}).click();await page.locator('.vic-event').first().waitFor()
 await page.keyboard.press('Escape');await page.getByRole('dialog').waitFor({state:'hidden'})
 for(const width of [1920,1440,1024,390]){await page.setViewportSize({width,height:1000});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,'No horizontal overflow at '+width);if(width===390)await page.screenshot({path:root+'after_mobile.png',fullPage:true})}
 await page.setViewportSize({width:1440,height:1000});await page.getByRole('tab',{name:'References',exact:true}).click()
 const refCount=await page.locator('.vic-reference-grid .vic-video-card').count();assert(refCount<=12)
 const stable={...counts};await page.waitForTimeout(3100);assert.deepEqual(counts,stable,'Terminal collection does not poll or remount repeatedly')
 assert.deepEqual(writes,[]);assert.deepEqual(errors,[])
 await writeFile(root+'request_counts.json',JSON.stringify({counts,errors,writes,initial_collection_reads:1,inspector_tab_refetches:0,viewports:[1920,1440,1024,390],terminal_polling:false},null,2)+'\n')
 await browser.close()
})
test('modal previews before creation/start, keyboard focus and explicit mocked start sequence',async()=>{
 const browser=await chromium.launch({headless:true});test.after(()=>browser.close());const {page,writes,errors}=await pageFor(browser,true)
 await page.goto(ui+'/#video-intelligence/analyze');const open=page.getByRole('button',{name:'New collection',exact:true}).first();await open.click()
 const dialog=page.getByRole('dialog',{name:'New collection',exact:true});await dialog.waitFor();assert.deepEqual(writes,[])
 await dialog.getByLabel('Collection name',{exact:true}).fill('Double Coverage preview')
 await dialog.getByLabel('YouTube',{exact:true}).fill('https://www.youtube.com/@DOUBL3COVERAGEPODCAST')
 await dialog.getByLabel('Instagram',{exact:true}).fill('https://www.instagram.com/doublecoverage/reels/')
 await dialog.getByRole('button',{name:'Add URL',exact:true}).click();await dialog.getByLabel('Reference URL 1',{exact:true}).fill('https://www.youtube.com/@DoubleCoverageCity')
 await dialog.getByRole('button',{name:'Preview collection',exact:true}).click();await dialog.getByLabel('Collection preview').waitFor()
 assert.equal(writes.length,1);assert(writes[0].path.endsWith('/preview'));assert.equal(writes[0].body.inputs.at(-1).kind,'creator')
 assert.match(await dialog.innerText(),/23h 46m/);assert.match(await dialog.innerText(),/Not configured/)
 await page.screenshot({path:root+'after_create_preview.png'})
 await dialog.getByRole('button',{name:'Start analysis',exact:true}).click();await page.waitForURL(/fixture_new_collection/)
 assert.deepEqual(writes.map(r=>r.path),['/api/video-intelligence/collections/preview','/api/video-intelligence/collections','/api/video-intelligence/collections/fixture_new_collection/discover','/api/video-intelligence/collections/fixture_new_collection/actions/start'])
 await page.goto(ui+'/#video-intelligence/analyze');await page.getByRole('button',{name:'New collection',exact:true}).first().click();await page.getByRole('dialog').waitFor();await page.keyboard.press('Escape');await page.getByRole('dialog').waitFor({state:'hidden'})
 assert.equal(await page.evaluate(()=>document.activeElement.textContent.includes('New collection')),true)
 assert.deepEqual(errors,[]);await browser.close()
})
test('verified cached relationship and source/edit alignment comparison',async()=>{
 const browser=await chromium.launch({headless:true});test.after(()=>browser.close());const {page,errors}=await pageFor(browser)
 await page.goto(ui+'/#video-intelligence/collections/'+gold);await page.locator('.vic-relationship').first().waitFor()
 assert(await page.locator('.vic-linked-cards button').count()>0)
 await page.screenshot({path:root+'cached_verified_relationships.png',fullPage:true})
 await page.getByRole('tab',{name:'Matches',exact:true}).click();await page.locator('.vic-match-card').first().waitFor()
 await page.locator('.vic-match-card .vic-alignment').first().waitFor();assert(await page.locator('.vic-match-card .vic-alignment').count()>0)
 assert.match(await page.locator('.vic-match-card').first().innerText(),/retained spans/)
 await page.screenshot({path:root+'cached_verified_matches.png',fullPage:true})
 await page.getByRole('button',{name:'Inspect reverse engineering',exact:true}).first().click();await page.getByRole('dialog').waitFor()
 await page.getByRole('tab',{name:'Source match',exact:true}).click();assert.match(await page.getByRole('dialog').innerText(),/verified removals/)
 await page.screenshot({path:root+'cached_reverse_inspector.png'})
 assert.deepEqual(errors,[]);await browser.close()
})

test('one parent polling loop loads terminal item state and then stops',async()=>{
 const browser=await chromium.launch({headless:true});test.after(()=>browser.close())
 const page=await browser.newPage({viewport:{width:1440,height:1000}});let statusReads=0,pageReads=0
 await page.route('**/api/**',async route=>{
  const req=route.request(),url=new URL(req.url());assert.equal(req.method(),'GET')
  if(url.pathname.startsWith('/api/video-intelligence/collections')){
   const response=await fetch(api+url.pathname+url.search);const body=await response.json()
   if(url.pathname==='/api/video-intelligence/collections/'+cid)body.status=++statusReads===1?'RUNNING':'PARTIAL'
   if(url.pathname.endsWith('/items')){++pageReads;if(pageReads>1)body.items=body.items.map((r,i)=>i? r:{...r,title:'Terminal source state loaded'})}
   return route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(body)})
  }
  return route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(url.pathname==='/api/setup'?{needs_setup:false,onboarded:true}:{items:[],jobs:[],settings:{},queue:[]})})
 })
 await page.goto(ui+'/#video-intelligence/collections/'+cid)
 await page.getByRole('button',{name:'Pause',exact:true}).waitFor()
 await page.getByRole('button',{name:'Inspect source: Terminal source state loaded',exact:true}).waitFor()
 const before=[statusReads,pageReads];await page.waitForTimeout(3100);assert.deepEqual([statusReads,pageReads],before)
 assert.equal(statusReads,2);assert.equal(pageReads,2)
 await browser.close()
})
