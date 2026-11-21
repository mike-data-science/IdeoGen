import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const contract = JSON.parse(await readFile(new URL('../../pipeline/ideogen_pipeline/captions/styles_v2.json', import.meta.url)))
const presets = contract.curated_presets.map(id=>contract.presets.find(p=>p.caption_preset_id===id))

test('five curated caption choices keep preset typography and placement without processing media', async () => {
  const browser=await chromium.launch({headless:true})
  const page=await browser.newPage({viewport:{width:1440,height:1000}})
  const errors=[];const requests=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.route('**/api/**',route=>{
    requests.push({method:route.request().method(),url:route.request().url()})
    const url=route.request().url()
    const body=url.includes('style-profiles')?{profiles:[]}:url.includes('/ig/')?{connected:false}:[]
    return route.fulfill({contentType:'application/json',body:JSON.stringify(body)})
  })
  try {
    await page.goto(`${process.env.UI_TEST_URL || 'http://127.0.0.1:4176'}/#home`)
    await page.getByRole('heading',{name:'Magic Clips',exact:true}).click()
    await page.getByPlaceholder('Paste a video URL to get started...').fill('https://example.test/cached-source')
    await page.getByRole('button',{name:'Create clips',exact:true}).click()
    await page.getByRole('button',{name:'Save & create',exact:true}).waitFor()
    assert.equal(await page.locator('.cs-caption-card').count(),5)
    for(const preset of presets){
      await page.getByRole('button',{name:preset.name,exact:true}).first().click()
      assert.equal(await page.getByLabel('Caption font',{exact:true}).inputValue(),preset.font_family)
      assert(Math.abs(Number(await page.getByLabel('Caption size').inputValue())-preset.font_size/5.625)<.06)
      assert.equal(await page.locator('.cs-caption-card.selected > strong').textContent(),preset.name)
      await page.evaluate(()=>document.fonts.ready)
      assert((await page.locator('.cs-caption-phrase > span').count())<=2)
      const fits=await page.locator('.cs-caption-phrase').evaluate(el=>[...el.children].every(line=>{const range=document.createRange();range.selectNodeContents(line);return range.getBoundingClientRect().width<=el.getBoundingClientRect().width+1}))
      assert(fits)
      const bg=await page.locator('.cs-caption-phrase').evaluate(el=>getComputedStyle(el).backgroundColor)
      assert.equal(bg==='rgba(0, 0, 0, 0)',preset.background_style==='none')
    }
    await page.getByLabel('Caption font',{exact:true}).selectOption('Inter')
    await page.getByRole('button',{name:'Text color',exact:true}).click()
    await page.getByRole('button',{name:'#ff5d70',exact:true}).click()
    await page.getByRole('button',{name:'IDEOGEN Punch',exact:true}).click()
    assert.equal(await page.getByLabel('Caption font',{exact:true}).inputValue(),'Inter')
    assert.equal(await page.locator('.cs-captions').evaluate(el=>getComputedStyle(el).color),'rgb(255, 93, 112)')
    const sample=await page.locator('.cs-captions').textContent()
    assert(sample.includes('$300K'))
    assert.equal(requests.filter(r=>r.url.includes('style-profiles')).length,1)
    assert.equal(requests.filter(r=>r.method==='POST').length,0)
    assert.deepEqual(errors,[])
    await page.screenshot({path:'artifacts/captions_mvp_v2/creative_setup_gallery.png',fullPage:true})
  } finally {await browser.close()}
})
