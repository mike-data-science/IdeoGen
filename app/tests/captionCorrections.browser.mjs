import test from 'node:test'
import assert from 'node:assert/strict'
import { chromium } from 'playwright'

test('caption correction saves, reports failures, retries, and survives editor reopen without rendering',async()=>{
  const browser=await chromium.launch({headless:true,channel:process.env.PLAYWRIGHT_CHANNEL || (process.platform==='win32'?'msedge':undefined)})
  try {
    const page=await browser.newPage({viewport:{width:1440,height:1000}})
    const errors=[],requests=[]
    page.on('pageerror',error=>errors.push(error.message))
    page.on('request',request=>{if(new URL(request.url()).pathname.startsWith('/api/'))requests.push(request.url())})
    const base=process.env.UI_TEST_URL || 'http://127.0.0.1:5173'
    await page.route(url => url.origin !== new URL(base).origin || url.pathname.endsWith('.mp4'), route => route.abort())
    page.setDefaultTimeout(60_000)
    await page.goto(`${base}/?demo=1#dashboard`,{waitUntil:'domcontentloaded'})
    await page.locator('#root button').first().waitFor()
    await page.evaluate(()=>{
      const original=window.fetch.bind(window)
      window.fetch=async(input,init)=>{
        const response=await original(input,init)
        if(String(input).includes('/edit/context')){
          const value=await response.json()
          if(!value.edit.cut_policy){
            value.edit.cut_policy='inherit'
            value.edit.retained_ranges=[[0,5],[10,30]]
            value.pause_preview={ranges:value.edit.retained_ranges,cuts:[]}
          }
          return new Response(JSON.stringify(value),{headers:{'Content-Type':'application/json'}})
        }
        return response
      }
      location.hash='#project/demo-conversation/clip/0/edit'
    })
    await page.getByRole('button',{name:'Demo · rendering off'}).waitFor()
    const first=await page.evaluate(async()=>{
      const result=await fetch('/api/jobs/demo-conversation/edit/context',{method:'POST',headers:{'Content-Type':'application/json'},body:'{"clip":0}'}).then(response=>response.json())
      const original=window.fetch.bind(window)
      window.failCaptionSave=true
      window.fetch=(input,init)=>String(input).endsWith('/edits') && init?.method==='PUT' && window.failCaptionSave ? Promise.resolve(new Response('Storage temporarily unavailable',{status:503})) : original(input,init)
      return result.words[0]
    })
    const panel=page.locator('.caption-correction-panel')
    await panel.locator('summary').click()
    await panel.getByRole('searchbox',{name:'Find a caption word'}).fill(first.word)
    await panel.getByRole('button',{name:first.word,exact:true}).first().click()
    await panel.getByRole('textbox',{name:'Replacement text'}).fill('CorrectedName')
    await panel.getByRole('button',{name:'Apply caption correction',exact:true}).click()
    await page.getByText('Changes could not be saved',{exact:true}).waitFor()
    await page.evaluate(()=>{window.failCaptionSave=false})
    await page.getByRole('button',{name:'Retry save',exact:true}).click()
    await page.getByText('Changes saved',{exact:true}).waitFor()
    const stored=await page.evaluate(async()=>fetch('/api/jobs/demo-conversation/edit/context',{method:'POST',headers:{'Content-Type':'application/json'},body:'{"clip":0}'}).then(response=>response.json()))
    assert.deepEqual(stored.edit.caption_corrections,[{start:first.start,end:first.end,original:first.word,replacement:'CorrectedName'}])
    assert.equal(stored.words[0].word,first.word)
    assert.equal(stored.edit.cut_policy,'inherit')
    assert.deepEqual(stored.edit.retained_ranges,[[0,5],[10,30]])
    await page.getByRole('button',{name:'Back to clip'}).click()
    await page.getByRole('button',{name:'Edit clip',exact:true}).click()
    await page.locator('.caption-correction-panel summary').click()
    await page.getByRole('searchbox',{name:'Find a caption word'}).fill('CorrectedName')
    assert(await page.locator('.caption-correction-panel').getByRole('button',{name:'CorrectedName',exact:true}).isVisible())
    await page.evaluate(()=>{
      const fetchBefore=window.fetch.bind(window)
      window.contextRequestsDuringSave=0
      window.holdNextEditSave=true
      window.fetch=async(input,init)=>{
        if(String(input).endsWith('/edit/context')) window.contextRequestsDuringSave++
        if(String(input).endsWith('/edits') && init?.method==='PUT' && window.holdNextEditSave){
          window.holdNextEditSave=false
          await new Promise(resolve=>{window.completeEditSave=resolve})
        }
        return fetchBefore(input,init)
      }
    })
    await panel.getByRole('button',{name:'CorrectedName',exact:true}).click()
    await panel.getByRole('textbox',{name:'Replacement text'}).fill('LatestName')
    await panel.getByRole('button',{name:'Apply caption correction',exact:true}).click()
    await page.waitForFunction(()=>typeof window.completeEditSave==='function')
    page.once('dialog',dialog=>dialog.accept())
    await page.getByRole('button',{name:'Back to clip'}).click()
    await page.waitForFunction(()=>window.contextRequestsDuringSave>0)
    const reviewContextRequests=await page.evaluate(()=>window.contextRequestsDuringSave)
    await page.getByRole('button',{name:'Edit clip',exact:true}).click()
    await page.getByText('loading timeline…',{exact:true}).waitFor()
    assert.equal(await page.evaluate(()=>window.contextRequestsDuringSave),reviewContextRequests)
    await page.evaluate(()=>window.completeEditSave())
    await panel.locator('summary').click()
    await panel.getByRole('searchbox',{name:'Find a caption word'}).fill('LatestName')
    await panel.getByRole('button',{name:'LatestName',exact:true}).waitFor()
    assert(await page.getByRole('button',{name:'Demo · rendering off'}).isDisabled())
    await page.getByRole('button',{name:'Framing',exact:true}).click()
    await page.getByText(/Saved generated cuts are preserved/).waitFor()
    await page.getByRole('button',{name:'Trim pauses',exact:true}).click()
    await page.getByText('Changes saved',{exact:true}).waitFor()
    const manual=await page.evaluate(async()=>fetch('/api/jobs/demo-conversation/edit/context',{method:'POST',headers:{'Content-Type':'application/json'},body:'{"clip":0}'}).then(response=>response.json()))
    assert.equal(manual.edit.cut_policy,'manual')
    assert.equal(manual.edit.retained_ranges,null)
    const otherSave=await page.evaluate(async edit=>{
      const response=await fetch('/api/jobs/demo-conversation/edits',{
        method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({'0':edit}),
      })
      return response.status
    },{...manual.edit,caption_corrections:[{...manual.edit.caption_corrections[0],replacement:'OtherEditorName'}]})
    assert.equal(otherSave,200)
    await page.getByRole('button',{name:'Captions',exact:true}).click()
    await panel.locator('summary').click()
    await panel.getByRole('searchbox',{name:'Find a caption word'}).fill('LatestName')
    await panel.getByRole('button',{name:'LatestName',exact:true}).click()
    await panel.getByRole('textbox',{name:'Replacement text'}).fill('StaleDraftName')
    await panel.getByRole('button',{name:'Apply caption correction',exact:true}).click()
    await page.getByText('This clip changed in another editor.',{exact:true}).waitFor()
    await panel.getByRole('searchbox',{name:'Find a caption word'}).fill('StaleDraftName')
    await panel.getByRole('button',{name:'StaleDraftName',exact:true}).waitFor()
    await page.getByRole('button',{name:'Discard draft and reload',exact:true}).click()
    await page.getByText('Changes saved',{exact:true}).waitFor()
    await panel.getByRole('searchbox',{name:'Find a caption word'}).fill('OtherEditorName')
    await panel.getByRole('button',{name:'OtherEditorName',exact:true}).waitFor()
    for(const width of [390,768]) {
      await page.setViewportSize({width,height:900})
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),`overflow at ${width}px`)
    }
    assert.deepEqual(errors,[])
    assert.deepEqual(requests,[])
  } finally {await browser.close()}
})
