// Real waiting state + explicit SYNTHETIC result transport. No review writes.
import fs from 'node:fs';import path from 'node:path';import assert from 'node:assert/strict';
import {chromium} from '/tmp/ideogen-ui-test/node_modules/playwright/index.mjs';
const fixture=JSON.parse(fs.readFileSync(process.env.GRAPHIC_EVALUATION_FIXTURE||fs.readFileSync('/tmp/ideogen-graphic-evaluation-browser-fixture-path.txt','utf8'),'utf8'));
const origin=process.env.TEST_ORIGIN||'http://127.0.0.1:5173';
const out=process.env.TEST_SCREENSHOTS||'/tmp/ideogen-graphic-evaluation-screenshots';fs.mkdirSync(out,{recursive:true});
const browser=await chromium.launch({headless:true});const page=await browser.newPage({viewport:{width:1440,height:900}});
let writes=0;const errors=[];page.on('pageerror',e=>errors.push(String(e)));
await page.route('**/api/**',async route=>{if(!['GET','HEAD'].includes(route.request().method())){writes++;return route.abort()}return route.continue()});
await page.goto(origin+'/#/system-lab/experiments?review=graphic-evaluation');
await page.getByRole('heading',{name:'Waiting for human review',exact:true}).waitFor();
assert.match(await page.locator('.gbe-count').innerText(),/0\s*\/\s*49/);
assert.equal(await page.locator('.gbe-table').count(),0);
await page.screenshot({path:path.join(out,'waiting-1440.png')});
await page.setViewportSize({width:1024,height:768});await page.screenshot({path:path.join(out,'waiting-1024.png')});
await page.route('**/api/system-lab/graphic-boundary-truth-v1/evaluation/status*',r=>r.fulfill({json:fixture.status}));
await page.route('**/api/system-lab/graphic-boundary-truth-v1/evaluation/items/*',r=>{
 const id=decodeURIComponent(new URL(r.request().url()).pathname.split('/').at(-1));
 const item=fixture.items.find(i=>i.candidate_id===id),review=fixture.reviews.find(i=>i.candidate_id===id);
 return r.fulfill({json:{item,review,failure:fixture.status.evaluation.failure_cases.find(i=>i.candidate_id===id)}})
});
await page.route('**/api/system-lab/graphic-boundary-truth-v1/items/*/assets/*',r=>{
 const id=new URL(r.request().url()).pathname.split('/').at(-1),asset=fixture.assets[id];
 assert.ok(asset&&asset.path.startsWith(fixture.root+'/'),'Only synthetic images allowed');
 return r.fulfill({contentType:'image/png',body:fs.readFileSync(asset.path)})
});
await page.getByRole('button',{name:'Refresh',exact:true}).click();
await page.getByText(/SYNTHETIC TEST DATA/).waitFor();await page.locator('.gbe-frame-pair img').first().waitFor();
assert.equal(await page.locator('.gbe-frame-pair img').count(),2);
assert.match(await page.locator('.gbe-workbench').innerText(),/UNKNOWN/);
await page.getByRole('button',{name:'Human truth',exact:true}).click();
await page.getByRole('button',{name:'eroded',exact:true}).last().click();
assert.equal(await page.getByRole('button',{name:'RANSAC matches',exact:true}).isDisabled(),true);
await page.getByRole('combobox',{name:'Case filter'}).selectOption('False mask');
assert.equal(await page.getByRole('combobox',{name:'Evaluated item'}).locator('option').count(),1);
await page.getByRole('combobox',{name:'Case filter'}).selectOption('All');
await page.screenshot({path:path.join(out,'synthetic-results-1024.png'),fullPage:true});
await page.setViewportSize({width:1440,height:900});await page.screenshot({path:path.join(out,'synthetic-results-1440.png'),fullPage:true});
assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth),false);
assert.equal(writes,0);assert.deepEqual(errors,[]);
await browser.close();console.log(JSON.stringify({waiting:'0/49; no metrics',synthetic_result_inspection:'PASS',sizes:[1440,1024],writes,errors,screenshots:out}));
