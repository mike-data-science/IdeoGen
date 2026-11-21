// GET-only inspection against real sealed artifacts, never synthetic candidates.
import fs from 'node:fs';import assert from 'node:assert/strict';import {chromium} from '/tmp/ideogen-ui-test/node_modules/playwright/index.mjs';
const origin=process.env.TEST_ORIGIN||'http://127.0.0.1:5173',out='/tmp/ideogen-sscd-retrieval-screenshots';fs.mkdirSync(out,{recursive:true});
const browser=await chromium.launch({headless:true}),page=await browser.newPage({viewport:{width:1440,height:1000}});let writes=0;const errors=[];
page.on('pageerror',e=>errors.push(String(e)));
await page.route('**/api/**',r=>{if(!['GET','HEAD'].includes(r.request().method())){writes++;return r.abort()}return r.continue()});
await page.goto(origin+'/#/system-lab/experiments?experiment=sscd-retrieval-baseline');
await page.getByRole('heading',{name:'SSCD retrieval baseline v1',exact:true}).waitFor();
await page.getByRole('combobox',{name:'SSCD retrieval query'}).waitFor();
const data=await (await page.request.get(origin+'/api/system-lab/visual-retrieval-v1/sscd-baseline')).json();
assert.equal(data.queries.length,80);assert.equal(data.truth,undefined);assert.equal(data.comparison,undefined);
assert.equal(await page.getByRole('button',{name:'SSCD wins',exact:true}).isDisabled(),true);
await page.waitForFunction(()=>{const i=document.querySelector('.sscd-query .vr-frame img');return i&&i.complete&&i.naturalWidth>0});
if(data.evaluation_available){
 await page.getByRole('heading',{name:'Video retrieval · same denominators'}).waitFor();assert.equal(await page.locator('.orb-table tbody tr').count(),6);
 await page.getByRole('button',{name:'Load evaluated truth',exact:true}).click();
 await page.waitForFunction(()=>!Array.from(document.querySelectorAll('button')).find(b=>b.textContent==='SSCD wins')?.disabled);
 const evaluated=await (await page.request.get(origin+'/api/system-lab/visual-retrieval-v1/sscd-baseline?include_truth=true')).json();
 assert.equal(evaluated.truth.length,80);
 await page.getByRole('button',{name:'SSCD wins',exact:true}).click();assert.equal(await page.locator('select option').count(),evaluated.comparison.modes.NO_PRIOR.rows.filter(r=>r.outcome==='SSCD_WINS').length);
 await page.getByRole('button',{name:'All queries',exact:true}).click();
 const held=evaluated.truth.find(t=>t.split==='HOLDOUT');await page.getByRole('combobox',{name:'SSCD retrieval query'}).selectOption(held.query_id);
 await page.getByText(new RegExp('HOLDOUT · '+held.truth_level.split('_')[0])).waitFor();
 await page.getByRole('button',{name:'RECORDED PRIOR',exact:true}).click();await page.getByRole('button',{name:'+ RANSAC',exact:true}).click();
 await page.locator('.orb-verifier').waitFor();assert.equal(await page.locator('.sscd-methods .orb-candidates article').count(),6);
 await page.getByRole('button',{name:'Branding control',exact:true}).click();await page.locator('.orb-artwork-control summary').click();
 await page.getByText('Repeated artwork · exact old wrong-video controls',{exact:true}).waitFor();
 await page.waitForFunction(()=>Array.from(document.querySelectorAll('.sscd-methods article img')).every(i=>i.complete&&i.naturalWidth>0));
}else{
 assert.equal(await page.getByRole('button',{name:'Load evaluated truth',exact:true}).isDisabled(),true);
 await page.getByText('No retrieval metrics until predictions and evaluation are sealed.',{exact:true}).waitFor();
}
for(const width of [1440,1024]){await page.setViewportSize({width,height:1000});await page.screenshot({path:`${out}/sscd-${data.evaluation_available?'evaluated':'waiting'}-${width}.png`,fullPage:true});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false)}
assert.equal(writes,0);assert.deepEqual(errors,[]);await browser.close();console.log(JSON.stringify({evaluated:data.evaluation_available,writes,errors,screenshots:out}));
