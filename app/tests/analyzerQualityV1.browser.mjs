import assert from 'node:assert/strict'
import test from 'node:test'
import {readFile,writeFile} from 'node:fs/promises'
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE || '/tmp/ideogen-ui-test/node_modules/playwright/index.mjs')
const ui=process.env.UI_URL || 'http://127.0.0.1:4177',api='http://127.0.0.1:8000',cid='analysis_collection_928f7302bcae4be9'
const root=new URL('../../artifacts/analyzer_quality_match_diagnostics_v1/',import.meta.url).pathname
const collection=JSON.parse(await readFile(root+'browser_collection.json','utf8'));collection.status='PARTIAL' // Freeze the UI clock only; no real collection write.
test('one summary, lazy match explanations, funnel filters, unknown evidence, keyboard and mobile',async()=>{
 const browser=await chromium.launch({headless:true});try{
 const page=await browser.newPage({viewport:{width:1440,height:1050}}),requests={},errors=[],writes=[]
 page.on('pageerror',e=>errors.push(e.message))
 await page.route('**/api/**',async route=>{
  const req=route.request(),u=new URL(req.url());requests[u.pathname+u.search]=(requests[u.pathname+u.search]||0)+1
  if(req.method()!=='GET'){writes.push(u.pathname);throw Error('Read-only validation')}
  const base='/api/video-intelligence/collections/'+cid
  if(u.pathname===base)return route.fulfill({json:collection})
  if(u.pathname.startsWith(base+'/quality/')){const r=await fetch(api+u.pathname+u.search);return route.fulfill({status:r.status,contentType:'application/json',body:await r.text()})}
  if(u.pathname.endsWith('/worker-status'))return route.fulfill({json:{workers:[],counts:{},platform_counts:{},tasks:[]}})
  if(u.pathname.endsWith('/items'))return route.fulfill({json:{items:[],total:0}})
  return route.fulfill({json:u.pathname==='/api/setup'?{needs_setup:false,onboarded:true}:{items:[],jobs:[],settings:{},queue:[]}})
 })
 await page.goto(ui+'/#video-intelligence/collections/'+cid)
 await page.getByRole('heading',{name:'Analysis coverage',exact:true}).waitFor()
 await page.getByRole('heading',{name:'Ready for learning',exact:true}).waitFor()
 await page.screenshot({path:root+'overview_coverage.png',fullPage:true})
 const base='/api/video-intelligence/collections/'+cid
 assert.equal(requests[base],1)
 assert.equal(Object.keys(requests).filter(p=>/quality\/references\/[^?]+/.test(p)).length,0)
 await page.getByRole('tab',{name:'Matches',exact:true}).click();await page.locator('.viq-reference').first().waitFor()
 assert.equal(requests[base],1,'Tabs reuse the one overview summary response')
 await page.screenshot({path:root+'match_funnel.png',fullPage:true})
 await page.getByRole('button',{name:/^\d+ Probable$/}).click();await page.locator('.viq-reference').first().waitFor()
 assert.equal(Object.keys(requests).filter(p=>/quality\/references\/[^?]+/.test(p)).length,0,'Filters do not load detail artifacts')
 const reference=page.locator('.viq-reference').first();await reference.click()
 const dialog=page.getByRole('dialog',{name:'Why this match?'});await dialog.waitFor();await dialog.getByText('Exact gates not met',{exact:true}).waitFor()
 assert.match(await dialog.innerText(),/Audio alignment/);assert.match(await dialog.innerText(),/Top source:/)
 await page.screenshot({path:root+'probable_explanation.png'})
 const keys=Object.keys(requests).filter(p=>/quality\/references\/[^?]+/.test(p));assert.equal(keys.length,1);assert.equal(requests[keys[0]],1)
 await page.keyboard.press('Escape');await dialog.waitFor({state:'hidden'});await reference.click();await dialog.waitFor();assert.equal(requests[keys[0]],1,'Reopening uses cached explanation')
 await page.keyboard.press('Escape');await dialog.waitFor({state:'hidden'})
 assert.equal(await page.evaluate(()=>document.activeElement.classList.contains('viq-reference')),true)
 await page.getByRole('combobox',{name:'Outcome',exact:true}).selectOption('NO_MATCH')
 await page.waitForTimeout(300);await page.getByRole('button',{name:/^\d+ References$/}).click();await page.waitForTimeout(200)
 await page.getByRole('combobox',{name:'Outcome',exact:true}).selectOption('WAITING_FOR_SOURCE');await page.waitForTimeout(300)
 await page.setViewportSize({width:390,height:900});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false)
 await page.screenshot({path:root+'mobile_diagnostics.png',fullPage:true})
 const before=JSON.stringify(requests);await page.waitForTimeout(3000);assert.equal(JSON.stringify(requests),before,'No request loop or terminal polling')
 assert.deepEqual(errors,[]);assert.deepEqual(writes,[])
 await writeFile(root+'request_counts.json',JSON.stringify({requests,errors,writes,summary_reads:requests[base],detail_reads:requests[keys[0]]},null,2))
 }finally{await browser.close()}
})
