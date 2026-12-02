import test from 'node:test'
import assert from 'node:assert/strict'
import { chromium } from 'playwright'
import fs from 'node:fs/promises'

test('shared creative styling preserves navigation and responsive workspaces',async()=>{
  const browser=await chromium.launch({headless:true,channel:process.env.PLAYWRIGHT_CHANNEL || (process.platform==='win32'?'msedge':undefined)})
  const folder=process.env.UI_REVIEW_DIR || 'C:/Users/Mike/Desktop/IdeoGen-research/ui-review/creative-workspace'
  const base=process.env.UI_TEST_URL || 'http://127.0.0.1:5173'
  const errors=[],requests=[]
  try {
    await fs.mkdir(folder,{recursive:true})
    const page=await browser.newPage()
    page.on('pageerror',error=>errors.push(error.message))
    page.on('request',request=>{if(new URL(request.url()).pathname.startsWith('/api/')) requests.push(request.url())})
    const routes=process.env.UI_REVIEW_ROUTES?.split(',') || ['clips','analytics','integrations','calendar','campaigns','pages','system-lab','video-intelligence/library','templates','template/stream-reframe/1','project/demo-conversation/clips','project/demo-conversation/clip/0/review','project/demo-conversation/clip/0/edit']
    for(const route of routes) {
      await page.setViewportSize({width:1440,height:1000})
      await page.goto(`${base}/?demo=1#${route}`,{waitUntil:'networkidle'})
      await page.locator('main,.editor-shell').first().waitFor()
      assert.equal(await page.locator('html').getAttribute('data-creative-ui'),'')
      for(const width of [1440,390]) {
        await page.setViewportSize({width,height:1000})
        await page.screenshot({path:`${folder}/${route.replaceAll('/','-')}-${width}.png`})
        const overflow=await page.evaluate(()=>{
          if(document.documentElement.scrollWidth<=innerWidth+1) return []
          return [...document.querySelectorAll('main *,.editor-shell *')].filter(element=>element.getBoundingClientRect().right>innerWidth+2 && getComputedStyle(element).position!=='fixed').slice(0,6).map(element=>element.className)
        })
        assert.deepEqual(overflow,[],`${route} overflows at ${width}px`)
        const overlaps=await page.evaluate(()=>{
          const fields=[...document.querySelectorAll('input,textarea,select')].filter(element=>
            !['hidden','file','checkbox','radio','range','color'].includes(element.type) &&
            element.checkVisibility() && element.getBoundingClientRect().width>0
          ).map(element=>({name:element.getAttribute('aria-label') || element.placeholder || element.className,rect:element.getBoundingClientRect()}))
          const collisions=[]
          for(let i=0;i<fields.length;i++)for(let j=i+1;j<fields.length;j++) {
            const a=fields[i],b=fields[j]
            if(Math.min(a.rect.right,b.rect.right)-Math.max(a.rect.left,b.rect.left)>2 &&
              Math.min(a.rect.bottom,b.rect.bottom)-Math.max(a.rect.top,b.rect.top)>2) collisions.push([a.name,b.name])
          }
          return collisions
        })
        assert.deepEqual(overlaps,[],`${route} fields overlap at ${width}px`)
      }
      console.log(`Checked ${route}`)
    }
    assert.deepEqual(errors,[])
    assert.deepEqual(requests,[],'Demo previews must not trigger backend processing')
  } finally {await browser.close()}
})
