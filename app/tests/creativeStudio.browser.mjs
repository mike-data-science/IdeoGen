import test from 'node:test'
import assert from 'node:assert/strict'
import { chromium } from 'playwright'
import fs from 'node:fs/promises'

test('creative studio keeps its compact rail, expanded navigation and mobile drawer usable',async()=>{
  const browser=await chromium.launch({headless:true,channel:process.env.PLAYWRIGHT_CHANNEL || (process.platform==='win32'?'msedge':undefined)})
  const folder=process.env.UI_REVIEW_DIR || 'C:/Users/Mike/Desktop/IdeoGen-research/ui-review/creative-studio'
  try {
    await fs.mkdir(folder,{recursive:true})
    const page=await browser.newPage({viewport:{width:1440,height:1000}})
    const errors=[],requests=[]
    page.on('pageerror',error=>errors.push(error.message))
    page.on('request',request=>{if(new URL(request.url()).pathname.startsWith('/api/'))requests.push(request.url())})
    await page.goto(`${process.env.UI_TEST_URL || 'http://127.0.0.1:5173'}/?demo=1#dashboard`,{waitUntil:'networkidle'})
    await page.getByRole('heading',{name:'Create clips',exact:true}).waitFor()
    assert.equal(await page.getByText('A different way to tell it',{exact:true}).count(),0)
    assert.equal(await page.getByText('Make it yours',{exact:true}).count(),0)
    assert.equal(await page.getByText('Sample projects',{exact:true}).count(),0)
    for(const [name,id] of [['Clipping','kinetic-viral'],['Gaming','stream-reframe'],['Podcasts','podcast-cohost']]) {
      const category=page.getByRole('link',{name,exact:true})
      assert((await category.boundingBox()).height<=126,`${name} row should stay compact`)
      const label=await category.locator('.dashboard-category-footer').boundingBox()
      const example=await category.locator('.dashboard-category-example').boundingBox()
      assert(label.y+label.height<=example.y+1,`${name} label should sit above its images`)
      assert.equal(await category.getAttribute('href'),`#template/${id}/1`)
      const source=category.locator('.dashboard-category-source')
      const sourceBounds=await source.boundingBox()
      assert(Math.abs(sourceBounds.width/sourceBounds.height-16/9)<.08,`${name} source should remain landscape`)
      assert.equal(await category.locator('.dashboard-category-portrait').count(),3)
      for(const portrait of await category.locator('.dashboard-category-portrait').all()) {
        const bounds=await portrait.boundingBox()
        assert(Math.abs(bounds.width/bounds.height-9/16)<.03,`${name} outputs should remain vertical`)
      }
      for(const image of await category.locator('img').all()) {
        assert(await image.evaluate(element=>element.complete && element.naturalWidth>0),`${name} image should load`)
        assert.equal(await image.evaluate(element=>getComputedStyle(element).objectFit),'contain')
      }
    }
    await page.screenshot({path:`${folder}/dashboard-desktop.png`})
    assert(await page.getByRole('button',{name:'Expand sidebar',exact:true}).isVisible())
    const input=page.getByRole('textbox',{name:'Video link'})
    assert((await input.boundingBox()).height>=30)
    await input.fill('https://www.youtube.com/watch?v=demo')
    assert(await page.getByRole('form',{name:'Create clips'}).getByRole('button',{name:'Create',exact:true}).isEnabled())
    await page.getByRole('button',{name:'More tools',exact:true}).click()
    assert(await page.getByRole('region',{name:'More studio tools'}).getByRole('button',{name:'Analytics',exact:true}).isVisible())
    await page.keyboard.press('Escape')
    assert.equal(await page.getByRole('button',{name:'More tools',exact:true}).getAttribute('aria-expanded'),'false')
    await page.getByRole('button',{name:'Expand sidebar',exact:true}).click()
    assert(await page.getByRole('button',{name:'System Lab',exact:true}).isVisible())
    await page.screenshot({path:`${folder}/dashboard-expanded.png`})
    const resize=page.getByRole('separator',{name:'Resize sidebar'})
    await resize.focus();await page.keyboard.press('ArrowRight')
    assert.equal(await resize.getAttribute('aria-valuenow'),'292')
    await page.getByRole('button',{name:'Collapse sidebar',exact:true}).click()
    await page.getByRole('button',{name:'Templates',exact:true}).click()
    await page.waitForTimeout(350)
    assert(await page.getByRole('button',{name:'New video',exact:false}).isVisible())
    await page.setViewportSize({width:390,height:900})
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'template page overflow at 390px')
    await page.screenshot({path:`${folder}/templates-390.png`})
    await page.setViewportSize({width:1440,height:1000})
    await page.screenshot({path:`${folder}/templates-desktop.png`})
    await page.getByRole('button',{name:'Dashboard',exact:true}).click()
    for(const width of [390,768]) {
      await page.setViewportSize({width,height:900})
      assert((await page.locator('.dashboard-category-list').boundingBox()).height<=402,`category rows too tall at ${width}px`)
      await page.screenshot({path:`${folder}/dashboard-${width}.png`})
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),`overflow at ${width}px`)
      await page.getByRole('button',{name:'Open navigation menu',exact:true}).click()
      const drawer=page.getByRole('dialog',{name:'Mobile navigation drawer'})
      assert(await drawer.isVisible())
      await page.keyboard.press('Escape')
      assert.equal(await page.getByRole('button',{name:'Open navigation menu',exact:true}).getAttribute('aria-expanded'),'false')
    }
    await page.emulateMedia({reducedMotion:'reduce'})
    assert.equal(await page.locator('.creative-storm>span').first().evaluate(element=>getComputedStyle(element).animationName),'none')
    assert.deepEqual(errors,[])
    assert.deepEqual(requests,[])
  } finally {await browser.close()}
})
