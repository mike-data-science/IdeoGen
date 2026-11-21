import test from 'node:test'
import assert from 'node:assert/strict'
import {writeFile} from 'node:fs/promises'
const {chromium}=await import('/tmp/ideogen-ui-test/node_modules/playwright/index.mjs')
const api='http://127.0.0.1:8000',ui='http://127.0.0.1:4181',root='/api/video-intelligence/learning/calibration',out='/data/IDEOGEN/artifacts/analyzer_human_calibration_v1/'
const read = path => fetch(api + path, {headers:{Connection:'close'}, signal:AbortSignal.timeout(15000)})
const summary=await(await read(root)).json()
const reference=summary.queue.find(q=>q.population==='DoubleCoverage')
const fixture=await(await read(root+'/references/'+reference.reference_id)).json()
let browser
test.before(async()=>browser=await chromium.launch({headless:true}));test.after(()=>browser.close())
test('frozen review, corrections and Learning are usable; synthetic judgments never reach real registry',async()=>{
 const page=await browser.newPage({viewport:{width:1440,height:1100}}),counts={},posts=[],errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 await page.route('**/api/**',async route=>{
  const request=route.request(),url=new URL(request.url());counts[url.pathname]=(counts[url.pathname]||0)+1
  if(request.method()!=='GET'){
   if(url.pathname===root+'/references/'+reference.reference_id+'/reviews'){
    const input=request.postDataJSON();posts.push(input)
    return route.fulfill({json:{...input,review_id:'browser-fixture-only',reviewed_at:'2026-10-16T00:00:00+00:00'}})
   }
   return route.abort()
  }
  if(url.pathname===root)return route.fulfill({json:summary})
  if(url.pathname===root+'/references/'+reference.reference_id)return route.fulfill({json:fixture})
  if(url.pathname.endsWith('/media'))return route.abort()
  if(url.pathname==='/api/video-intelligence/library')return route.fulfill({json:{items:[],total:0}})
  if(url.pathname==='/api/video-intelligence/learning')return route.fulfill({json:{items:[],total:0,counts:{source_groups:0},review_status_counts:{}}})
  if(url.pathname.startsWith('/api/video-intelligence/')){
   try {
    const response=await read(url.pathname+url.search)
    return await route.fulfill({status:response.status,contentType:'application/json',body:await response.text()})
   } catch {return route.abort().catch(()=>{})}
  }
  return route.fulfill({json:{items:[],jobs:[],settings:{},connected:false}})
 })
 await page.goto(ui+'/#video-intelligence/learning')
 const profile=page.getByRole('region',{name:'Editing profile'})
 await profile.getByRole('heading',{name:'Double Coverage editing profile'}).waitFor()
 await profile.getByRole('combobox',{name:'Frozen reference'}).waitFor()
 assert.equal(await profile.getByText('Insufficient evidence',{exact:true}).count()>=6,true)
 await page.screenshot({path:out+'learning_profile.png',fullPage:true})
 await profile.getByRole('combobox',{name:'Frozen reference'}).selectOption(reference.reference_id)
 const review=page.getByRole('region',{name:'Observation review'})
 await review.getByRole('heading',{name:'Review frozen observations'}).waitFor()
 await review.getByRole('combobox',{name:'Modality'}).selectOption('Caption/Text')
 await review.locator('.cal-observation').first().click()
 await review.getByRole('textbox',{name:'Reviewer name'}).fill('Browser fixture only')
 await page.screenshot({path:out+'observation_review.png',fullPage:true})
 await review.getByRole('button',{name:'~ Partial',exact:true}).click()
 await review.getByRole('textbox',{name:'Corrected type'}).fill('HEADLINE')
 await review.getByRole('spinbutton',{name:'Start seconds'}).fill('0')
 await review.getByRole('spinbutton',{name:'End seconds'}).fill('1')
 await review.getByRole('button',{name:'Save judgment',exact:true}).click()
 await review.getByRole('status').getByText('Judgment saved.',{exact:false}).waitFor()
 assert.equal(posts.length,1);assert.equal(posts[0].human_verdict,'PARTIAL');assert.equal(posts[0].corrected_label,'HEADLINE')
 for(const width of [1920,1440,1024,390]){
  await page.setViewportSize({width,height:1100});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false)
 }
 await page.screenshot({path:out+'review_mobile.png',fullPage:true})
 await page.waitForTimeout(1200);assert.equal(counts[root+'/references/'+reference.reference_id],1)
 assert.deepEqual(errors,[])
 await page.setViewportSize({width:1440,height:1100})
 const cid=reference.collection_id,id=reference.item_id
 await page.goto(ui+'/#video-intelligence/collections/'+cid+'?view=references&item='+id)
 const dialog=page.getByRole('dialog');await dialog.getByRole('checkbox',{name:'Review observations'}).check()
 await dialog.getByRole('heading',{name:'Review frozen observations'}).waitFor()
 await dialog.getByRole('button',{name:/^Captions:/}).first().focus();await page.keyboard.press('Enter')
 assert.equal(await dialog.getByRole('combobox',{name:'Modality'}).inputValue(),'Caption/Text')
 await page.screenshot({path:out+'collection_review.png',fullPage:true})
 assert.equal((await(await read(root)).json()).precision.history_record_count,summary.precision.history_record_count)
 await writeFile(out+'browser_request_counts.json',JSON.stringify({counts,mocked_posts:posts.length,real_writes:0,errors},null,2))
 await page.close()
})
