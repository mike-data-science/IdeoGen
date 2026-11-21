import test from 'node:test'
import assert from 'node:assert/strict'
import {mkdir} from 'node:fs/promises'
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'/tmp/ideogen-ui-test/node_modules/playwright/index.mjs')
const ui=process.env.UI_TEST_URL||'http://127.0.0.1:4181',out='/data/IDEOGEN/artifacts/backup_v2/'
await mkdir(out,{recursive:true})
const initial={schema_version:'backup_status_v2',phase:'not_started',latest_run:null,latest_verified:null,history:[],connection:{connected:true,status:'CONNECTED',container_display:'existing-container'},can_create:true,local_export_configured:true,legacy:{status:'restore_verified',scope:'Dataset only; not a complete VM backup'}}
const plan={object_count:10150,total_bytes:53239863939,already_remote:10100,missing_remote:50,bytes_to_upload:10485760,reused_bytes:53229378179,database_count:6,registry_count:8,excluded_count:74,pending_count:4,fatal_count:0,ready:true}
const run={backup_id:'backup_fixture',created_at:'2026-10-15T21:00:00Z',status:'VALIDATING',backend:'azure',snapshot_id:'a'.repeat(64),...plan,uploaded_objects:0,reused_objects:0,uploaded_bytes:0,restore_verified:false,requires_upload_approval:true,dry_run:plan,errors:[]}
async function setup(browser,value=structuredClone(initial)){
 const page=await browser.newPage({viewport:{width:1440,height:1000}}),requests=[],writes=[],errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 await page.route('**/api/**',async route=>{
  const req=route.request(),path=new URL(req.url()).pathname;requests.push(path)
  if(path==='/api/dataset/backup/status')return route.fulfill({json:value})
  if(path==='/api/dataset/backup'&&req.method()==='POST'){
   const body=req.postDataJSON();writes.push(body)
   if(body.action==='prepare')Object.assign(value,{phase:'awaiting_approval',latest_run:structuredClone(run),history:[structuredClone(run)]})
   if(body.action==='upload')Object.assign(value,{phase:'running',latest_run:{...run,status:'UPLOADING',requires_upload_approval:false,uploaded_objects:3,reused_objects:5000}})
   return route.fulfill({status:202,json:{phase:'running',backup_id:run.backup_id}})
  }
  if(path==='/api/dataset/backup/connection')return route.fulfill({json:value.connection})
  if(path==='/api/video-intelligence/learning')return route.fulfill({json:{counts:{},review_status_counts:{},items:[],total:0}})
  return route.fulfill({json:path==='/api/setup'?{needs_setup:false,onboarded:true}:{items:[],jobs:[],settings:{},connected:false}})
 })
 return {page,requests,writes,errors,value}
}
let browser
test.before(async()=>{browser=await chromium.launch({headless:true})})
test.after(()=>browser.close())
test('existing Backup route, explicit approval, progress, bounded polling, responsive and focus',async()=>{
 const {page,requests,writes,errors}=await setup(browser)
 await page.goto(ui+'/#dataset/backups')
 const panel=page.getByRole('region',{name:'Backups',exact:true})
 await panel.getByRole('heading',{name:'Backups',exact:true}).waitFor()
 assert.equal(new URL(page.url()).hash,'#video-intelligence/learning?panel=backups')
 await page.waitForTimeout(600)
 assert.equal(requests.filter(p=>p==='/api/dataset/backup/status').length,1)
 assert.equal(requests.filter(p=>p==='/api/video-intelligence/learning').length,0)
 await page.screenshot({path:out+'backup_status.png',fullPage:true})
 await panel.getByRole('button',{name:'Create backup',exact:true}).click()
 await panel.getByRole('heading',{name:'Snapshot ready for approval'}).waitFor()
 assert.deepEqual(writes,[{action:'prepare',backend:'azure'}])
 assert.equal(await panel.getByRole('button',{name:'Start upload'}).isEnabled(),true)
 await page.screenshot({path:out+'backup_prepared.png',fullPage:true})
 page.once('dialog',d=>d.dismiss())
 await panel.getByRole('button',{name:'Start upload'}).click()
 assert.equal(writes.length,1)
 page.once('dialog',d=>d.accept())
 await panel.getByRole('button',{name:'Start upload'}).click()
 await panel.getByRole('heading',{name:'Uploading',exact:true}).waitFor()
 assert.equal(writes.length,2)
 assert.equal(writes[1].backup_id,'backup_fixture')
 await page.screenshot({path:out+'backup_progress.png',fullPage:true})
 for(const width of [1920,1440,1024,390]){
  await page.setViewportSize({width,height:1000})
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false)
 }
 await page.screenshot({path:out+'backup_mobile.png',fullPage:true})
 await page.getByRole('button',{name:'Overview',exact:true}).click()
 await page.waitForTimeout(300)
 const stopped=requests.filter(p=>p==='/api/dataset/backup/status').length
 await page.waitForTimeout(2800)
 assert.equal(requests.filter(p=>p==='/api/dataset/backup/status').length,stopped)
 await page.goBack();await panel.waitFor()
 await page.reload();await panel.waitFor()
 await page.keyboard.press('Tab')
 assert.equal(await page.evaluate(()=>document.activeElement!==document.body),true)
 assert.deepEqual(errors,[])
 console.log('Backup requests stop off-panel; all writes intercepted; no cloud operation.')
 await page.close()
})
test('missing Azure configuration disables large upload and preserves unknown totals',async()=>{
 const value={...structuredClone(initial),connection:{connected:false,status:'NOT_CONFIGURED'},can_create:false,local_export_configured:false}
 const {page,writes,errors}=await setup(browser,value)
 await page.goto(ui+'/#video-intelligence/learning?panel=backups')
 const panel=page.getByRole('region',{name:'Backups',exact:true})
 await panel.getByRole('heading',{name:'Backups',exact:true}).waitFor()
 await panel.getByText('Not configured',{exact:true}).first().waitFor()
 assert.equal(await panel.getByRole('button',{name:'Create backup',exact:true}).isEnabled(),false)
 await panel.getByText('Unknown',{exact:true}).waitFor()
 assert.deepEqual(writes,[]);assert.deepEqual(errors,[])
 await page.close()
})

test('older running API gives a controlled deployment message instead of crashing',async()=>{
 const {page,errors,writes}=await setup(browser,{phase:'not_started'})
 await page.goto(ui+'/#video-intelligence/learning?panel=backups')
 await page.getByRole('alert').getByText('Backup v2 needs the updated backend.',{exact:false}).waitFor()
 assert.deepEqual(errors,[]);assert.deepEqual(writes,[])
 assert.equal(await page.getByRole('button',{name:'Start upload'}).count(),0)
 await page.close()
})
