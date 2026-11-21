import test from 'node:test'
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const base = process.env.UI_TEST_URL || 'http://127.0.0.1:8000'
const root = '/api/video-intelligence/creators'
let browser, creator

test.before(async () => {
  browser = await chromium.launch({ headless: true })
  const list = await (await fetch(base + root)).json()
  creator = await (await fetch(base + root + '/' + list.creators[0].id)).json()
})
test.after(async () => { await browser?.close() })
async function pageForFixtures() {
  const page = await browser.newPage({ viewport: { width:1440, height:1000 } })
  await page.route('**/api/**', route => route.request().method() === 'GET' ? route.continue() : route.abort())
  await page.route('**/thumbnail*', route => route.fulfill({ status:404 }))
  return page
}

test('Find creator: explicit local preview, existing opens without fetch, ESC and history', async () => {
  const page = await pageForFixtures(), reads=[], writes=[]
  page.on('request', request => { if (new URL(request.url()).pathname.startsWith(root)) (request.method()==='GET'?reads:writes).push(request.url()) })
  await page.route('**' + root + '/lookup', route => route.fulfill({ json:{state:'existing',platform:'youtube',normalized_source:creator.canonical_channel_url,creator} }))
  try {
    await page.goto(base + '/#video-intelligence/discover')
    await page.getByRole('heading', {name:creator.display_name, exact:true}).waitFor()
    assert.equal(reads.length,1)
    await page.getByRole('button', {name:'Find creator',exact:true}).click()
    await page.getByRole('textbox', {name:'Channel URL or @handle'}).fill('@creator')
    assert.equal(writes.length,0)
    await page.getByRole('button', {name:'Preview creator'}).click()
    await page.getByRole('link', {name:'Open creator',exact:true}).click()
    await page.locator('.vi-catalog-grid li').first().waitFor()
    assert.equal(new URL(page.url()).hash, '#video-intelligence/creator/' + creator.id)
    assert.equal(writes.length,1); assert.equal(reads.length,2)
    await page.goBack(); await page.getByRole('button',{name:'Find creator',exact:true}).waitFor()
    await page.getByRole('button',{name:'Find creator',exact:true}).click()
    await page.keyboard.press('Escape')
    assert.equal(await page.getByRole('dialog').count(),0)
    assert.equal(await page.getByRole('button',{name:'Find creator',exact:true}).evaluate(button => button === document.activeElement),true)
    await page.waitForTimeout(700)
    assert.equal(writes.length,1)
    await page.goForward(); await page.locator('.vi-catalog-grid li').first().waitFor()
  } finally { await page.close() }
})

test('Fixture new creator: explicit fetch then refresh, no polling or automatic activity', async () => {
  const page = await pageForFixtures(); let lookups=0,adds=0,refreshes=0,reads=0
  const fixture={...creator,id:99,display_name:'Fixture creator',videos:[],video_count:0}
  await page.route('**'+root+'/lookup', route => { lookups++; return route.fulfill({json:{state:'not_in_catalog',platform:'youtube',normalized_source:'https://youtube.com/@fixture',handle:'fixture',creator:null}}) })
  await page.route('**'+root, route => route.request().method()==='POST' ? (adds++,route.fulfill({json:{state:'updated',creator_id:99,video_count:0}})) : route.continue())
  await page.route('**'+root+'/99', route => { reads++; return route.fulfill({json:fixture}) })
  await page.route('**'+root+'/99/refresh', async route => { refreshes++; await new Promise(resolve=>setTimeout(resolve,150)); return route.fulfill({json:{state:'updated',creator_id:99,video_count:0}}) })
  try {
    await page.goto(base + '/#video-intelligence/discover')
    await page.getByRole('button',{name:'Find creator',exact:true}).click()
    await page.getByRole('textbox',{name:'Channel URL or @handle'}).fill('@fixture')
    await page.getByRole('button',{name:'Preview creator'}).click()
    const add=page.getByRole('button',{name:'Add creator & fetch catalog',exact:true})
    await add.waitFor(); assert.equal(adds,0)
    await add.click()
    await page.getByRole('heading',{name:'Fixture creator',exact:true}).waitFor()
    assert.equal(adds,1); assert.equal(lookups,1); assert.equal(reads,1); assert.equal(refreshes,0)
    await page.getByRole('button',{name:'Refresh catalog',exact:true}).click()
    await page.getByText('Refreshing catalog…',{exact:true}).waitFor()
    await page.getByText('Catalog updated · 0 known videos',{exact:true}).waitFor()
    await page.waitForTimeout(700)
    assert.equal(refreshes,1); assert.equal(reads,2)
    for (const width of [1440,1920,760]) {
      await page.setViewportSize({width,height:1000})
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false)
    }
    await page.reload(); await page.getByRole('heading',{name:'Fixture creator',exact:true}).waitFor()
    assert.equal(refreshes,1)
  } finally { await page.close() }
})

test('101-video catalog: selection, independent bulk outcomes, local filters/search have no requests', async () => {
  const page = await pageForFixtures(); let reads=0,adds=0,submitted
  const fixture={...creator,id:99,display_name:'Fixture creator',video_count:101,
    videos:Array.from({length:101},(_,i)=>({...creator.videos[0],id:i+1,title:'Fixture video '+(i+1),source_identity:null,identity_state:'unresolved',possible_sources:[],analysis_available:false,local_available:null}))}
  await page.route('**'+root+'/99', route=>{reads++;return route.fulfill({json:fixture})})
  await page.route('**'+root+'/99/library', route=>{
    adds++;submitted=route.request().postDataJSON().video_ids
    return route.fulfill({json:{results:submitted.map((id,i)=>({video_id:id,state:['already_in_library','added','possible_match','could_not_resolve'][i%4],identity_id:i===3?null:'fixture-source'}))}})
  })
  try {
    await page.goto(base + '/#video-intelligence/creator/99')
    await page.getByRole('heading',{name:'Fixture creator',exact:true}).waitFor()
    assert.equal(await page.getByRole('checkbox').count(),0)
    await page.getByRole('button',{name:'Select videos',exact:true}).click()
    for (let i=1;i<=4;i++) await page.getByRole('checkbox',{name:'Select Fixture video '+i,exact:true}).check()
    await page.getByText('4 selected',{exact:true}).waitFor()
    await page.getByRole('searchbox',{name:'Search videos'}).fill('Fixture video 1')
    await page.getByRole('combobox',{name:'Sort',exact:true}).selectOption('newest')
    assert.equal(reads,1)
    await page.getByRole('button',{name:'Add to Library',exact:true}).click()
    await page.getByText('Library handoff results (4)',{exact:true}).waitFor()
    assert.deepEqual(submitted,[1,2,3,4]); assert.equal(adds,1)
    await page.getByText('Already in Library',{exact:true}).waitFor()
    await page.getByText('Possible existing source',{exact:true}).waitFor()
    await page.getByText('Could not resolve',{exact:true}).waitFor()
    await page.getByRole('searchbox',{name:'Search videos'}).fill('')
    await page.getByRole('combobox',{name:'Source link',exact:true}).selectOption('unresolved')
    while (await page.getByRole('button',{name:/Show more/}).count()) await page.getByRole('button',{name:/Show more/}).click()
    assert.equal(await page.locator('.vi-catalog-grid li').count(),101)
    await page.getByRole('button',{name:'Clear selection',exact:true}).click()
    await page.getByText('0 selected',{exact:true}).waitFor()
    await page.waitForTimeout(700)
    assert.equal(reads,2); assert.equal(adds,1)
    await page.screenshot({path:'/tmp/vi-discover-selection-v1.png',fullPage:false})
  } finally { await page.close() }
})
