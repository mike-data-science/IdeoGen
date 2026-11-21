// Compatibility check for the learned-style review entry; all real writes blocked.
import {chromium} from '/tmp/ideogen-ui-test/node_modules/playwright/index.mjs';
import fs from 'node:fs';
const out=new URL('../../artifacts/reference_style_learning_v1/',import.meta.url).pathname,origin=process.env.IDEOGEN_UI_TEST_URL||'http://127.0.0.1:8000';
const browser=await chromium.launch({headless:true}),page=await browser.newPage({viewport:{width:1440,height:1050}}),reads=[],errors=[];
page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(r.url().includes('/learning/calibration'))reads.push(r.url())});
await page.route('**/api/**',r=>['GET','HEAD'].includes(r.request().method())?r.continue():r.abort());
await page.goto(origin+'/#video-intelligence/review');await page.getByRole('link',{name:'Teach IDEOGEN',exact:true}).first().click();
await page.getByRole('heading',{name:'Speaker fills the frame',exact:true}).waitFor({timeout:60000});
await page.getByRole('button',{name:/^Captions/}).click();await page.getByRole('heading',{name:/Captions/}).waitFor();
const seek=await page.locator('video').evaluate(v=>v.currentTime);
if(await page.getByLabel('What should we call you?').count()){await page.getByLabel('What should we call you?').fill('UI verification — no submit');await page.getByRole('button',{name:'Start reviewing',exact:true}).click()}
if(await page.getByRole('button',{name:'Yes',exact:true}).isDisabled())throw Error('Decision unavailable after reviewer setup');
const details=reads.filter(r=>/\/references\/[^/]+$/.test(r));if(details.length!==1)throw Error('Repeated detail reads');
await page.reload();await page.getByRole('button',{name:'Yes',exact:true}).waitFor({timeout:60000});
await page.getByRole('link',{name:'Short approvals',exact:true}).click();await page.getByLabel('Status',{exact:true}).waitFor();await page.goBack();await page.getByRole('button',{name:'Yes',exact:true}).waitFor({timeout:60000});
await page.setViewportSize({width:390,height:844});if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1))throw Error('Mobile overflow');if(errors.length)throw Error(errors.join('\n'));
fs.writeFileSync(out+'review_navigation_validation.json',JSON.stringify({summary_and_detail_reads:reads,initial_detail_requests:details.length,default_category:'Frame',caption_jump:true,seek_seconds:seek,direct_reload:true,back_forward:true,review_posts:0,errors},null,2));await browser.close();
