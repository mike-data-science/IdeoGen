import test from 'node:test'
import assert from 'node:assert/strict'
import {readFile,writeFile} from 'node:fs/promises'
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
const root=new URL('../../artifacts/automated_analyzer_real_collection_v1/',import.meta.url)
const prepared=JSON.parse(await readFile(new URL('prepared_collection.json',root)))
const expected=JSON.parse(await readFile(new URL('dry_run.json',root)))
test('real metadata collection preview is clear, read only, responsive and does not poll DRAFT',async()=>{
 const browser=await chromium.launch({headless:true});test.after(()=>browser.close())
 const page=await browser.newPage({viewport:{width:1440,height:1000}}),counts={},errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 await page.route('**/api/**',async route=>{
  const req=route.request(),url=new URL(req.url());assert.equal(req.method(),'GET','preview must not write')
  if(url.pathname.startsWith('/api/video-intelligence/collections')){
   counts[url.pathname]=(counts[url.pathname]||0)+1
   const response=await fetch('http://127.0.0.1:8714'+url.pathname+url.search)
   return route.fulfill({status:response.status,contentType:'application/json',body:Buffer.from(await response.arrayBuffer())})
  }
  return route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(url.pathname==='/api/setup'?{needs_setup:false,onboarded:true}:{items:[],jobs:[],settings:{},queue:[]})})
 })
 await page.goto('http://127.0.0.1:4175/#video-intelligence/collections/'+prepared.collection_id)
 const analyzer=page.getByRole('region',{name:'Automated Analyzer',exact:true})
 await analyzer.getByRole('heading',{name:'Double Coverage',exact:true}).waitFor()
 const preview=page.getByRole('region',{name:'Collection preview',exact:true});await preview.waitFor()
 assert.match(await preview.innerText(),new RegExp(String(expected.social_items_discovered)))
 assert.match(await preview.innerText(),/Unknown · rate limited/)
 assert.match(await preview.innerText(),/Unknown · not configured/)
 assert.match(await preview.innerText(),/23\.8/)
 assert.match(await preview.innerText(),/Need download\s+189/)
 await analyzer.getByRole('button',{name:'Start analysis',exact:true}).waitFor()
 const before={...counts};await page.waitForTimeout(3200);assert.deepEqual(counts,before)
 await page.screenshot({path:new URL('collection_preview_1440.png',root).pathname,fullPage:true})
 for(const width of [900,390]){
  await page.setViewportSize({width,height:1000});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false)
  if(width===390)await page.screenshot({path:new URL('collection_preview_390.png',root).pathname,fullPage:true})
 }
 await analyzer.getByRole('link',{name:'All collections',exact:true}).click()
 await analyzer.getByRole('heading',{name:'New analysis collection',exact:true}).waitFor()
 await analyzer.getByLabel('Social creator profiles').waitFor()
 await page.goBack();await preview.waitFor()
 await page.goForward();await analyzer.getByRole('heading',{name:'New analysis collection',exact:true}).waitFor()
 await page.keyboard.press('Tab');assert(await page.evaluate(()=>document.activeElement.tagName!=='BODY'))
 assert.deepEqual(errors,[])
 await writeFile(new URL('browser_validation.json',root),JSON.stringify({passed:true,requests:counts,errors,viewports:[1440,900,390],no_writes:true,draft_polling:false,back_forward:true},null,2)+'\n')
 await browser.close()
})
