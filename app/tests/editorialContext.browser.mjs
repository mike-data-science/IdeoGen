import test from 'node:test'
import assert from 'node:assert/strict'
import { chromium } from 'playwright'

test('editorial review preserves legacy results, blocks demo writes and resets creator/date scope',async()=>{
  const browser=await chromium.launch({headless:true,channel:process.env.PLAYWRIGHT_CHANNEL || (process.platform==='win32'?'msedge':undefined)})
  const base=process.env.UI_TEST_URL || 'http://127.0.0.1:5173'
  const errors=[]
  try {
    const page=await browser.newPage({viewport:{width:1440,height:1000}})
    page.on('pageerror',error=>errors.push(error.message))
    await page.goto(`${base}/?demo=1#project/demo-conversation/clip/0/review`,{waitUntil:'networkidle'})
    await page.locator('.editorial-context-panel > summary').click()
    assert(await page.getByRole('button',{name:'Load notes',exact:true}).isDisabled())
    assert.equal(await page.getByText('Platform fit',{exact:true}).count(),0)
    assert.equal(await page.getByText('Clip score',{exact:true}).count(),0)
    const fixture=await page.evaluate(async()=>{
      const data=await import('/src/demo/data.ts')
      return {jobs:data.demoJobs(),results:data.demoResults('demo-conversation'),context:data.demoEditContext('demo-conversation',0),lifecycle:data.demoLifecycle('demo-conversation')}
    })
    let saved=[],assessments=[]
    fixture.results.clipping_evidence={chapter_map:{chapters:[{start_ms:0,end_ms:30000,title:'Opening topic'}],event_windows:[],control_windows:[]}}
    await page.route('**/api/**',async route=>{
      const url=new URL(route.request().url())
      let data={}
      if(url.pathname.includes('/editorial-context/creators/')) {
        if(url.pathname.endsWith('/revoke')) {saved=saved.map(note=>({...note,approved:false}));data={revoked:true}}
        else if(route.request().method()==='POST') {const note={...route.request().postDataJSON(),id:'n1'};saved.push(note);data={note}}
        else data={notes:saved}
      } else if(url.pathname.endsWith('/editorial-context/assess')) {
        assessments.push(route.request().postDataJSON())
        data={assessment:{status:'needs_review',concerns:['Missing name context'],fan_relevance:'unknown'},notes:saved}
      } else if(url.pathname.endsWith('/results')) data=fixture.results
      else if(url.pathname.endsWith('/lifecycle')) data=fixture.lifecycle
      else if(url.pathname.endsWith('/edit/context')) data=fixture.context
      else if(url.pathname==='/api/jobs') data=fixture.jobs
      await route.fulfill({json:data})
    })
    await page.goto(`${base}/?demo=0#project/demo-conversation/clips`,{waitUntil:'networkidle'})
    await page.locator('.source-chapter-map > summary').click()
    await page.getByText('Opening topic',{exact:true}).waitFor()
    await page.getByRole('button',{name:'Open matching clip',exact:true}).click()
    await page.locator('.editorial-context-panel > summary').click()
    await page.getByLabel('Creator identifier (required)').fill('alex')
    await page.getByLabel('Source / as-of date (required)').fill('2026-11-20')
    await page.getByRole('button',{name:'Assess context',exact:true}).click()
    await page.getByRole('region',{name:'Editorial context assessment'}).waitFor()
    assert.equal(assessments[0].as_of,Date.UTC(2026,10,20)/1000)
    await page.getByLabel('Source / as-of date (required)').fill('2026-11-19')
    assert.equal(await page.getByRole('region',{name:'Editorial context assessment'}).count(),0)
    await page.getByLabel('Context note',{exact:true}).fill('Alex hosts the chess tournament.')
    await page.getByLabel('Supporting quote',{exact:true}).fill('Alex hosts the chess tournament.')
    await page.getByLabel('Creator identifier (required)').fill('other')
    assert.equal(await page.getByLabel('Context note',{exact:true}).inputValue(),'')
    assert.equal(await page.getByLabel('Supporting quote',{exact:true}).inputValue(),'')
    assert.equal(saved.length,0,'No note should be saved implicitly')
    await page.getByLabel('Context note',{exact:true}).fill('Alex hosts chess tournaments.')
    await page.getByLabel('Supporting quote',{exact:true}).fill('Alex hosts chess tournaments.')
    await page.locator('#ecp-editor-approved').check()
    await page.getByRole('button',{name:'Save context note',exact:true}).click()
    await page.getByRole('button',{name:'Revoke approval',exact:true}).click()
    await page.getByText('Approval revoked. Evidence is retained.',{exact:true}).waitFor()
    assert.equal(saved.length,1)
    assert.equal(saved[0].approved,false)
    await page.setViewportSize({width:390,height:1000})
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    assert.deepEqual(errors,[])
  } finally {await browser.close()}
})
