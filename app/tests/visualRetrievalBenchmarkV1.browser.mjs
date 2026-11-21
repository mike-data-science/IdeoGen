// GET-only browser inspection of real recorded previews; no inference, candidates or reviews.
import fs from 'node:fs';import path from 'node:path';import assert from 'node:assert/strict';
import {chromium} from '/tmp/ideogen-ui-test/node_modules/playwright/index.mjs';
const origin=process.env.TEST_ORIGIN||'http://127.0.0.1:5173',out=process.env.TEST_SCREENSHOTS||'/tmp/ideogen-visual-retrieval-foundation-screenshots';fs.mkdirSync(out,{recursive:true});
const browser=await chromium.launch({headless:true}),page=await browser.newPage({viewport:{width:1440,height:900}});let writes=0;const errors=[];
page.on('pageerror',e=>errors.push(String(e)));
await page.route('**/api/**',r=>{if(!['GET','HEAD'].includes(r.request().method())){writes++;return r.abort()}return r.continue()});
await page.goto(origin+'/#/system-lab/experiments?experiment=visual-retrieval');
await page.getByText('Benchmark foundation ready',{exact:true}).waitFor();await page.getByText('No retrieval benchmark executed',{exact:true}).first().waitFor();
assert.equal(await page.locator('.vr-candidate-slots strong').count(),5);assert.ok((await page.locator('.vr-candidate-slots').innerText()).includes('NOT RUN'));assert.equal(await page.locator('.vr-candidate-slots img').count(),0);
const img=page.getByAltText('Real cached edited query frame');await img.waitFor();await page.waitForFunction(()=>{const i=document.querySelector('.vr-frame img');return i&&i.complete&&i.naturalWidth>0});
assert.ok((await img.getAttribute('src')).startsWith('/api/system-lab/visual-retrieval-v1/frames/'));
await page.getByRole('button',{name:/ORB \/ RANSAC verification/}).click();assert.match(await page.locator('.vr-stage').innerText(),/reused logo/);
await page.locator('.vr-methods button').filter({has:page.getByText('SSCD',{exact:true})}).click();assert.match(await page.locator('.vr-methods').innerText(),/Retrieval adapter unavailable/);
const querySelect=page.getByRole('combobox',{name:'Recorded retrieval query'});const options=await querySelect.locator('option').all();const top=await querySelect.locator('option').filter({hasText:'TOP REGION'}).first().getAttribute('value');await querySelect.selectOption(top);await page.getByText('TOP REGION',{exact:true}).waitFor();
await page.getByRole('button',{name:'ERODED',exact:true}).click();assert.match(await page.locator('.vr-query-layout aside').innerText(),/Mask overlay UNKNOWN/);
assert.equal(await page.getByRole('button',{name:'HUMAN TRUTH MASK',exact:true}).isDisabled(),true);
for(const width of [1440,1024]){await page.setViewportSize({width,height:width===1440?900:768});await page.screenshot({path:path.join(out,`foundation-${width}.png`)});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false)}
assert.equal(writes,0);assert.deepEqual(errors,[]);await browser.close();console.log(JSON.stringify({queries:options.length,recorded_frame:'PASS',pipeline:'PASS',candidate_images:0,writes,errors,screenshots:out}));
