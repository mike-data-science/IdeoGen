import assert from 'node:assert/strict';import fs from 'node:fs';import {chromium} from '/tmp/ideogen-ui-test/node_modules/playwright/index.mjs';
const origin=process.env.IDEOGEN_UI_TEST_URL||'http://127.0.0.1:8000',root='/api/video-intelligence/learning/calibration',out=new URL('../../artifacts/human_review_ux_v2/',import.meta.url).pathname;
const summary=await(await fetch(origin+root+'/teaching')).json(),reference=summary.queue[0],detail=await(await fetch(origin+root+'/references/'+reference.reference_id)).json();
const browser=await chromium.launch({headless:true});
for(const mode of ['loading','error','empty','save-error']){
 const context=await browser.newContext({viewport:{width:1440,height:1000}}),page=await context.newPage();let calls=0,posts=0;
 await page.route('**/api/**',async route=>{const req=route.request(),path=new URL(req.url()).pathname;
  if(path===root+'/teaching'){calls++;if(mode==='loading')await new Promise(r=>setTimeout(r,1500));if(mode==='error'&&calls===1)return route.fulfill({status:503,json:{detail:'Fixture unavailable'}});return route.fulfill({json:mode==='empty'?{queue:[]}:summary});}
  if(path===root+'/references/'+reference.reference_id)return route.fulfill({json:detail});
  if(req.method()==='POST'&&path.endsWith('/reviews')){posts++;return route.fulfill({status:503,json:{detail:'Fixture failure'}})}
  return ['GET','HEAD'].includes(req.method())?route.continue():route.abort();
 });
 await page.goto(origin+'/#video-intelligence/review?mode=observations');
 if(mode==='loading'){await page.getByLabel('Loading reference videos',{exact:true}).waitFor();await page.screenshot({path:out+'loading.png'});}
 if(mode==='error'){await page.getByRole('heading',{name:'Couldn’t load review data.',exact:true}).waitFor();await page.screenshot({path:out+'error.png'});await page.getByRole('button',{name:'Retry',exact:true}).click();await page.getByRole('heading',{name:'Speaker fills the frame',exact:true}).waitFor({timeout:60000});}
 if(mode==='empty'){await page.getByRole('heading',{name:'No reference videos to review yet',exact:true}).waitFor();await page.screenshot({path:out+'empty.png'});}
 if(mode==='save-error'){await page.getByLabel('What should we call you?').fill('Failure fixture');await page.getByRole('button',{name:'Start reviewing',exact:true}).click();await page.getByRole('button',{name:'Yes',exact:true}).click();await page.getByRole('alert').waitFor();assert.ok((await page.locator('.teach-progress').innerText()).includes('0 of'));await page.waitForTimeout(500);assert.equal(posts,1);await page.getByRole('heading',{name:'Speaker fills the frame',exact:true}).waitFor();}
 if(mode!=='save-error')assert.equal(posts,0);
 await context.close();
}
await browser.close();fs.writeFileSync(out+'state_validation.json',JSON.stringify({skeleton:true,retry:true,empty:true,failed_save_does_not_advance:true,no_automatic_retry:true,real_writes:0},null,2));
