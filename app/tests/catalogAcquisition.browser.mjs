import test from 'node:test'
import assert from 'node:assert/strict'
const { chromium }=await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const base=process.env.UI_TEST_URL || 'http://127.0.0.1:8000'
const root='/api/video-intelligence'
let browser,real,creator

test.before(async()=>{
  browser=await chromium.launch({headless:true})
  real=await (await fetch(base+root+'/library/source_identity_186ad3ede7866fa0')).json()
  const creators=await(await fetch(base+root+'/creators')).json()
  creator=await(await fetch(base+root+'/creators/'+creators.creators[0].id)).json()
})
test.after(async()=>{await browser?.close()})
async function fixturePage(){
  const page=await browser.newPage({viewport:{width:1440,height:1000}})
  await page.route('**/api/**',route=>route.request().method()==='GET'?route.continue():route.abort())
  await page.route('**/thumbnail*',route=>route.fulfill({status:404}))
  const item={...real,identity_id:'fixture-source',source_title:'Catalog fixture source',creator:'Fixture creator',
    local_available:false,metadata_only:true,local_media_refs:[],media_sha256:null,analyzer_job_ids:[],source_job_ids:[],project_ids:[],
    normalized_url:'https://youtube.com/watch?v=fixture001',creator_catalog_metadata:[{creator_source_id:99}],
    source_analysis_available:false,transcript_available:false,story_available:false,visual_evidence_available:false,audio_evidence_available:false,
    short_count:0,training_example_count:0,review_count:0,preference_count:0,performance_record_count:0,dataset_source_ids:[],
    match_evidence:[],identity_state:'unresolved',visibility_state:'active',duration_s:2979,thumbnail_url:null}
  let reads=0,acquires=0,statusReads=0,analyses=0,saved=false
  await page.route('**'+root+'/library/fixture-source',route=>{reads++;return route.fulfill({json:saved?{...item,local_available:true,metadata_only:false,media_sha256:'a'.repeat(64)}:item})})
  await page.route('**'+root+'/library/fixture-source/analysis-status',route=>route.fulfill({json:{status:'not_analyzed',job_id:null,current_stage:null,progress:null,error_summary:null,evidence:{transcript:'not_yet',story:'not_yet',visual:'not_yet',audio:'not_yet'}}}))
  await page.route('**'+root+'/library/fixture-source/reference-shorts',route=>route.fulfill({json:{shorts:[]}}))
  await page.route('**'+root+'/library/fixture-source/acquire',async route=>{acquires++;await new Promise(resolve=>setTimeout(resolve,100));return route.fulfill({json:{status:'downloading',intake_id:'fixture-intake',identity_id:'fixture-source'}})})
  await page.route('**'+root+'/sources/intakes/fixture-intake',route=>{statusReads++;saved=true;return route.fulfill({json:{status:'saved',progress:100,identity_id:'fixture-source',message:null,error:null}})})
  await page.route('**'+root+'/library/fixture-source/analyze',route=>{analyses++;return route.fulfill({json:{status:'queued',job_id:'fixture-job'}})})
  return {page,item,counts:()=>({reads,acquires,statusReads,analyses}),setSaved:value=>{saved=value}}
}

test('Creator selection → source: explicit download, stable identity, explicit Analyze and Back/Forward',async()=>{
 const {page,counts}=await fixturePage();let adds=0
 const video={...creator.videos[0],id:1,title:'Catalog fixture source',source_identity:null,identity_state:'unresolved',possible_sources:[],local_available:false,analysis_available:false}
 await page.route('**'+root+'/creators/99',route=>route.fulfill({json:{...creator,id:99,display_name:'Fixture creator',video_count:1,videos:[video]}}))
 await page.route('**'+root+'/creators/99/library',route=>{adds++;return route.fulfill({json:{results:[{video_id:1,state:'added',identity_id:'fixture-source',media_state:'metadata_only',source_route:'#video-intelligence/source/fixture-source'}]}})})
 try {
  await page.goto(base+'/#video-intelligence/creator/99')
  await page.getByRole('button',{name:'Select videos',exact:true}).click()
  await page.getByRole('checkbox',{name:'Select Catalog fixture source'}).check()
  await page.getByRole('button',{name:'Add to Library',exact:true}).click()
  await page.getByRole('link',{name:'Open source',exact:true}).click()
  await page.getByText('Media not downloaded',{exact:true}).waitFor()
  assert.equal(counts().acquires,0);assert.equal(counts().analyses,0);assert.equal(adds,1)
  assert.equal(await page.getByRole('button',{name:'Analyze source',exact:true}).count(),0)
  assert.equal(await page.getByRole('button',{name:'Back to creator',exact:true}).count(),1)
  const button=page.getByRole('button',{name:'Download source',exact:true})
  await button.evaluate(element=>{element.dispatchEvent(new MouseEvent('click',{bubbles:true}));element.dispatchEvent(new MouseEvent('click',{bubbles:true}))})
  await page.getByText('Media available. Analyze when you’re ready.',{exact:true}).waitFor()
  await page.getByRole('button',{name:'Analyze source',exact:true}).waitFor()
  assert.deepEqual(counts(),{reads:2,acquires:1,statusReads:1,analyses:0})
  await page.waitForTimeout(700);assert.equal(counts().statusReads,1)
  await page.getByRole('button',{name:'Analyze source',exact:true}).click()
  await page.waitForURL('**/#video-intelligence/source/fixture-source/analyze')
  assert.equal(counts().analyses,1)
  await page.goBack();await page.getByRole('heading',{name:'Catalog fixture source',exact:true}).waitFor()
  await page.goForward();await page.waitForURL('**/#video-intelligence/source/fixture-source/analyze')
  assert.equal(counts().acquires,1)
  await page.goBack();await page.getByRole('button',{name:'Back to Library'}).click()
  await page.waitForURL('**/#video-intelligence/library')
  assert.equal(counts().acquires,1)
 } finally{await page.close()}
})

test('Authentication failure is explicit, stops polling and does not expose Analyze',async()=>{
 const {page,counts}=await fixturePage()
 await page.route('**'+root+'/sources/intakes/fixture-intake',route=>route.fulfill({json:{status:'failed',progress:0,error:'authentication_required',message:'Authentication required for this source.'}}))
 try {
  await page.goto(base+'/#video-intelligence/source/fixture-source')
  await page.getByRole('button',{name:'Download source',exact:true}).click()
  await page.getByText('Authentication required for this source.',{exact:true}).waitFor()
  assert.equal(await page.getByRole('button',{name:'Analyze source',exact:true}).count(),0)
  const snapshot=counts();await page.waitForTimeout(800);assert.deepEqual(counts(),snapshot)
  assert.equal(counts().analyses,0)
  await page.screenshot({path:'/tmp/catalog-source-acquisition-v1.png',fullPage:true})
 }finally{await page.close()}
})
