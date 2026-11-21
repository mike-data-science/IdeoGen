import test from 'node:test'
import assert from 'node:assert/strict'
import {mkdir,writeFile} from 'node:fs/promises'
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'/tmp/ideogen-ui-test/node_modules/playwright/index.mjs')
const cid='analysis_collection_928f7302bcae4be9',base=`/api/video-intelligence/collections/${cid}`,output='/data/IDEOGEN/artifacts/source_operations_ui_v1/'
await mkdir(output,{recursive:true})
const frozen=await(await fetch('http://127.0.0.1:8000'+base+'/sources/operations')).json()
await writeFile(output+'browser_snapshot.json',JSON.stringify(frozen,null,2))
async function pageFor(browser,fixture=false){
 const page=await browser.newPage({viewport:{width:1440,height:1200}}),counts={},errors=[],writes=[]
 page.on('pageerror',e=>errors.push(e.message));page.setDefaultTimeout(20000)
 const data=structuredClone(frozen)
 if(fixture){
  const item=data.items.find(i=>i.primary_state==='DOWNLOADED')||data.items[0]
  item.primary_state='DOWNLOADING';item.reason='Uploading from laptop';item.progress=.63;item.title='Fixture · Source upload progress'
  item.flags.media_available=false;item.flags.match_ready=false;item.stages.media.state='RUNNING';item.stages.index.state='WAITING'
 }
 await page.route('**/api/**',async route=>{
  const req=route.request(),url=new URL(req.url());counts[url.pathname]=(counts[url.pathname]||0)+1
  if(req.method()!=='GET'){writes.push(url.pathname);return route.abort()}
  if(url.pathname===base+'/sources/operations')return route.fulfill({json:data})
  if(url.pathname.startsWith(base+'/sources/operations/')){
   const id=url.pathname.split('/').at(-1);const response=await fetch('http://127.0.0.1:8000'+url.pathname)
   return route.fulfill({status:response.status,contentType:'application/json',body:await response.text()})
  }
  if(url.pathname===base){const response=await fetch('http://127.0.0.1:8000'+url.pathname);return route.fulfill({status:response.status,contentType:'application/json',body:await response.text()})}
  return route.fulfill({json:url.pathname==='/api/setup'?{needs_setup:false,onboarded:true}:{items:[],jobs:[],settings:{},queue:[]}})
 })
 await page.goto('http://127.0.0.1:4181/#video-intelligence/collections/'+cid+'?view=sources')
 await page.getByRole('heading',{name:'32 Full sources'}).waitFor();await page.locator('.sop-card').first().waitFor()
 await page.waitForTimeout(700)
 return {page,counts,errors,writes,data}
}
test('real Sources operation cards, filters, lazy detail, navigation and responsive widths',async()=>{
 const browser=await chromium.launch({headless:true});test.after(()=>browser.close())
 const {page,counts,errors,writes,data}=await pageFor(browser)
 assert.equal(await page.locator('.sop-card').count(),data.items.length)
 assert.equal(counts[base+'/sources/operations'],1)
 assert.equal(Object.keys(counts).filter(k=>k.includes('/evidence')).length,0)
 assert.equal(Object.keys(counts).filter(k=>k.includes('/sources/operations/')).length,0)
 assert.equal(Object.keys(counts).filter(k=>k===base+'/items').length,0)
 await page.screenshot({path:output+'sources_overview.png'})
 const ready=page.locator('.sop-card.state-INDEXED,.sop-card.state-READY').first()
 const green=await ready.locator('.sop-status').evaluate(el=>getComputedStyle(el).color)
 assert.equal(green,'rgb(24, 115, 72)');await ready.screenshot({path:output+'source_ready.png'})
 const failed=page.locator('.sop-card.state-FAILED').first()
 assert.equal(await failed.locator('.sop-status').evaluate(el=>getComputedStyle(el).color),'rgb(177, 50, 64)')
 await failed.screenshot({path:output+'source_failed.png'});assert(await failed.getByRole('button',{name:'Retry',exact:true}).isDisabled())
 const readyCount=data.items.filter(i=>['READY','INDEXED'].includes(i.primary_state)).length
 await page.getByRole('navigation',{name:'Filter source status'}).getByRole('button',{name:/Ready/}).click()
 assert.equal(await page.locator('.sop-card').count(),readyCount)
 await page.getByRole('navigation',{name:'Filter source status'}).getByRole('button',{name:/Waiting/}).click()
 assert(await page.locator('.sop-card.state-DOWNLOADED').count()>0)
 await page.getByRole('navigation',{name:'Filter source status'}).getByRole('button',{name:/All sources/}).click()
 const running=page.locator('.sop-card.state-ANALYZING .sop-card-open');const open=await running.count()?running.first():ready.locator('.sop-card-open');await open.click()
 const dialog=page.getByRole('dialog');await dialog.waitFor();await dialog.locator('.sop-technical').waitFor()
 await page.screenshot({path:output+'source_detail.png'})
 assert.equal(Object.keys(counts).filter(k=>k.includes('/sources/operations/')).length,1)
 assert.equal(await dialog.locator('.sop-technical').getAttribute('open'),null)
 assert.equal(Object.keys(counts).filter(k=>k.includes('/evidence')).length,0)
 await page.keyboard.press('Escape');await dialog.waitFor({state:'hidden'})
 await page.goForward();await dialog.waitFor();await page.reload();await page.getByRole('dialog').waitFor();await page.getByRole('dialog').getByRole('button',{name:'Close detail'}).click();await page.getByRole('dialog').waitFor({state:'hidden'})
 for(const width of [1920,1440,1024,390]){
  await page.setViewportSize({width,height:1100});await page.waitForTimeout(150)
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),'No horizontal overflow at '+width)
  await page.screenshot({path:output+`sources_${width}.png`})
 }
 await page.setViewportSize({width:1440,height:1200})
 await page.waitForTimeout(5200)
 assert((counts[base+'/sources/operations']||0)<=6,'Bounded five-second status polling')
 await page.locator('.sop-card').last().scrollIntoViewIfNeeded();assert(await page.locator('.sop-card').last().isVisible())
 assert.equal(writes.length,0);assert.deepEqual(errors,[])
 await writeFile(output+'request_validation.json',JSON.stringify({counts,errors,writes,readyCount,total:data.total},null,2))
 await page.close()
})
test('missing real download state uses explicit fixture, known and indeterminate progress',async()=>{
 const browser=await chromium.launch({headless:true});test.after(()=>browser.close())
 const {page,errors,writes}=await pageFor(browser,true)
 const download=page.locator('.sop-card.state-DOWNLOADING').first();await download.waitFor()
 assert.match(await download.innerText(),/63%/)
 assert.equal(await download.getByRole('progressbar').getAttribute('value'),'0.63')
 await page.screenshot({path:output+'source_downloading.png'})
 await page.route('**'+base+'/sources/operations',route=>{
  const data=structuredClone(frozen);data.items[0].primary_state='DOWNLOADING';data.items[0].progress=null;data.items[0].reason='Downloading';route.fulfill({json:data})
 })
 await page.getByRole('button',{name:'Refresh status'}).click()
 const unknown=page.locator('.sop-card.state-DOWNLOADING').first();await unknown.getByText('Progress not reported').waitFor()
 assert.equal(await unknown.getByRole('progressbar').getAttribute('value'),null)
 assert.equal(writes.length,0);assert.deepEqual(errors,[])
 await page.close()
})
