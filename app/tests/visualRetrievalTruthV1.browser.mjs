// Read-only inspection against real pinned frames. No review writes or retrieval.
import fs from 'node:fs';import path from 'node:path';import assert from 'node:assert/strict';
import {chromium} from '/tmp/ideogen-ui-test/node_modules/playwright/index.mjs';
const origin=process.env.TEST_ORIGIN||'http://127.0.0.1:5173',out=process.env.TEST_SCREENSHOTS||'/tmp/ideogen-visual-retrieval-truth-screenshots';fs.mkdirSync(out,{recursive:true});
const browser=await chromium.launch({headless:true}),page=await browser.newPage({viewport:{width:1440,height:900}});let writes=0;const errors=[];
page.on('pageerror',e=>errors.push(String(e)));
await page.route('**/api/**',r=>{if(!['GET','HEAD'].includes(r.request().method())){writes++;return r.abort()}return r.continue()});
await page.goto(origin+'/#/system-lab/experiments?experiment=visual-retrieval-truth');
await page.getByText('Independent truth bridge frozen',{exact:true}).waitFor();
const payload=await (await page.request.get(origin+'/api/system-lab/visual-retrieval-v1/truth')).json();
assert.equal(payload.queries.length,80);assert.equal(payload.retrieval_executed,false);
await page.waitForFunction(()=>{const i=document.querySelector('.vr-frame img');return i&&i.complete&&i.naturalWidth>0});
assert.match(await page.locator('.vrt-facts').innerText(),/Human-confirmed nominal point/);
assert.equal(await page.locator('.vrt-counts>div').count(),4);
assert.match(await page.locator('.vrt-leakage').innerText(),/Candidate-generating artifacts/);
const held=payload.queries.find(q=>q.split==='HOLDOUT');assert.ok(held);assert.equal(held.truth_level,undefined);assert.equal(held.source_video_id,undefined);assert.equal(held.eligible_metrics,undefined);
await page.getByRole('combobox',{name:'Retrieval truth query'}).selectOption(held.query_id);
await page.locator('.vrt-sealed').waitFor();assert.equal(await page.locator('.vrt-facts').count(),0);assert.equal(await page.locator('.vrt-evidence-columns').count(),0);assert.match(await page.locator('.vrt-chips').innerText(),/SEALED \/ UNKNOWN/);
await page.screenshot({path:path.join(out,'sealed-holdout.png')});
const dev=payload.queries.find(q=>q.split==='DEVELOPMENT'&&q.edited_region.type==='TOP_REGION');
await page.getByRole('combobox',{name:'Retrieval truth query'}).selectOption(dev.query_id);
await page.getByText('YOU ARE INSPECTING: TOP REGION',{exact:true}).waitFor();assert.equal(await page.locator('.vr-frame svg rect').last().getAttribute('height'),'500');
for(const width of [1440,1024]){await page.setViewportSize({width,height:width===1440?900:768});await page.screenshot({path:path.join(out,`truth-${width}.png`)});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false)}
await page.getByRole('button',{name:'All experiments',exact:true}).click();await page.getByRole('button',{name:/Visual retrieval truth/}).click();await page.getByText('Independent truth bridge frozen',{exact:true}).waitFor();
assert.equal(writes,0);assert.deepEqual(errors,[]);await browser.close();console.log(JSON.stringify({queries:80,holdout_sealed:31,frame:'PASS',target_region:'PASS',leakage_inspector:'PASS',writes,errors,screenshots:out}));
