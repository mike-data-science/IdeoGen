import test from 'node:test'
import assert from 'node:assert/strict'
import { chromium } from 'playwright'

test('Campaigns keeps discovery separate from sample video projects and makes no live calls in demo', async () => {
  const browser=await chromium.launch({ headless:true, channel:process.env.PLAYWRIGHT_CHANNEL || (process.platform==='win32'?'msedge':undefined) })
  try {
    const page=await browser.newPage({ viewport:{width:1440,height:1000} })
    const errors=[],requests=[]
    page.on('pageerror',error=>errors.push(error.message))
    page.on('request',request=>{if(new URL(request.url()).pathname.startsWith('/api/')) requests.push(request.url())})
    await page.goto(`${process.env.UI_TEST_URL || 'http://127.0.0.1:5173'}/?demo=1#campaigns`,{waitUntil:'networkidle'})
    const discover=page.getByRole('button',{name:'Discover campaigns',exact:true})
    assert.equal(await discover.getAttribute('aria-pressed'),'true')
    assert(await page.getByText(/Design preview · live collection is off/).isVisible())
    await page.getByRole('button',{name:'My campaigns',exact:true}).click()
    assert(await page.locator('.campaign-card').count()>0)
    await discover.click()
    for(const width of [390,768]) {
      await page.setViewportSize({width,height:900})
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),`overflow at ${width}px`)
    }
    assert.deepEqual(errors,[])
    assert.deepEqual(requests,[])
  } finally { await browser.close() }
})

test('saved session stays unverified and enrollment-gated briefs stay visibly restricted',async()=>{
  const browser=await chromium.launch({headless:true,channel:process.env.PLAYWRIGHT_CHANNEL || (process.platform==='win32'?'msedge':undefined)})
  try {
    const page=await browser.newPage()
    const errors=[];page.on('pageerror',error=>errors.push(error.message))
    await page.goto(`${process.env.UI_TEST_URL || 'http://127.0.0.1:5173'}/?demo=1#dashboard`,{waitUntil:'networkidle'})
    await page.evaluate(()=>{
      const original=window.fetch.bind(window)
      window.fetch=async(input,init)=>{
        const url=String(input)
        if(url.endsWith('/campaign-discovery/status'))return new Response(JSON.stringify({session:{state:'available_unverified'},counts:{total_campaigns:2}}),{headers:{'Content-Type':'application/json'}})
        if(url.endsWith('/campaign-discovery/campaigns'))return new Response(JSON.stringify({items:[
          {id:'fixture-pending',title:'Unprocessed listing',rules_status:'pending'},
          {id:'fixture-gated',title:'Campaign requiring enrollment',rules_status:'access_required',last_access_mode:'saved_session',observed_details:{sections:{budget:'Fixture budget: $500.'},coverage:'Test fixture only'}},
        ]}),{headers:{'Content-Type':'application/json'}})
        return original(input,init)
      }
      location.hash='#campaigns'
    })
    await page.getByText(/Saved account session loaded · access unverified/).waitFor()
    assert(await page.getByText('Details pending',{exact:true}).isVisible())
    await page.getByRole('button',{name:/Campaign requiring enrollment/}).click()
    assert(await page.getByText(/full requirements need access on the campaign website/).isVisible())
    await page.getByText('Collected page sections',{exact:true}).click()
    assert(await page.getByText('Fixture budget: $500.',{exact:true}).isVisible())
    assert.deepEqual(errors,[])
  } finally {await browser.close()}
})
