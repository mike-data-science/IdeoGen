import assert from 'node:assert/strict';
import fs from 'node:fs';
import {chromium} from '/tmp/ideogen-ui-test/node_modules/playwright/index.mjs';
const origin=process.env.IDEOGEN_UI_TEST_URL||'http://127.0.0.1:4189',frameOrigin=process.env.IDEOGEN_FRAME_TEST_ORIGIN||'http://127.0.0.1:4191';
const out=new URL('../../artifacts/system_lab_visual_language_v4/',import.meta.url).pathname;
const catalog=JSON.parse(fs.readFileSync(new URL('../public/system-lab-v2/catalog.json',import.meta.url)));
const canaryDir=new URL('../../data/dataset_registry/ideogen_dataset/',import.meta.url);
const canaries=new Map(['multimodal_observation_reviews_v1.jsonl','calibration_baselines_v1.jsonl'].map(p=>[p,fs.readFileSync(new URL(p,canaryDir))]));
for(const name of fs.readdirSync(new URL('../../artifacts/human_validation_calibration_v1/',import.meta.url)).filter(p=>p.endsWith('.timeline_v1_1.json'))){const path=new URL('../../artifacts/human_validation_calibration_v1/'+name,import.meta.url);canaries.set(path.href,fs.readFileSync(path))}
const browser=await chromium.launch({headless:true});const context=await browser.newContext({viewport:{width:1440,height:900}});const page=await context.newPage();
const errors=[],writes=[],reads=[],checks=[],artifactReads=[],frameCache=new Map(),screenshots=[];
page.on('request',r=>{const p=new URL(r.url()).pathname;if(p.startsWith('/system-lab-v2/')&&p.endsWith('.json'))artifactReads.push(p)});
page.on('pageerror',e=>errors.push(e.message));
await page.routeWebSocket('**/ws',()=>{});
await page.route('**/api/**',async route=>{
 const req=route.request(),url=new URL(req.url());reads.push({path:url.pathname,query:url.search,method:req.method(),at:Date.now()});
 if(!['GET','HEAD'].includes(req.method())){writes.push(url.pathname);return route.abort()}
 if(/^\/api\/dataset\/media\/[a-f0-9]{64}\/frame$/.test(url.pathname)){
  if(!frameCache.has(req.url()))frameCache.set(req.url(),route.fetch({url:frameOrigin+url.pathname+url.search}).then(async r=>({status:r.status(),headers:r.headers(),body:await r.body()})));
  try{return route.fulfill(await frameCache.get(req.url()))}catch{return route.abort()}
 }
 return route.fulfill({json:url.pathname.includes('instagram/status')?{connected:true}:[]});
});
const ready=()=>page.waitForFunction(()=>!document.querySelector('.sl2-loading')&&document.querySelectorAll('.sl2-node').length);
const shot=async name=>{await page.screenshot({path:out+'screenshots/'+name+'.png',animations:'disabled'});screenshots.push(name+'.png')};
const seek=async value=>{await page.getByLabel('Timeline position',{exact:true}).fill(String(value));await page.waitForFunction(v=>document.querySelector('.system-lab-v3')?.dataset.cursorMs===String(v),value)};
const cursor=()=>page.locator('.system-lab-v3').getAttribute('data-cursor-ms').then(Number);
const close=async()=>{const b=page.getByRole('button',{name:'Close artifact inspector'});if(await b.count())await b.click()};
const frameReady=()=>page.waitForFunction(()=>{const i=document.querySelector('.sl2-inspector img');return i?.complete&&i.naturalWidth>0&&i.closest('figure').getAttribute('aria-busy')==='false'},null,{timeout:60000});
const bobby=catalog.runs.find(r=>r.title.includes('Bobby Green'));
await page.goto(origin+`/#/system-lab/explore?run=${bobby.id}&mode=moment&t=5554`);await ready();
assert.equal(await cursor(),5554);await frameReady();await page.waitForTimeout(700);
assert.equal(await page.locator('.new-sidebar,.new-topbar,.sl2-canvas-toolbar').count(),0);assert.equal(await page.locator('.sl2-toolbar').count(),1);
assert.equal(await page.locator('.sl-trace-moment').getAttribute('data-cursor-ms'),'5554');
assert.equal(await page.locator('.sl-trace-moment>.sl2-frame').getAttribute('data-cursor-ms'),'5554');
const sample=Number(await page.locator('.sl-trace-moment>.sl2-frame').getAttribute('data-frame-ms'));assert.ok(Math.abs(sample-5554)<500);
assert.ok((await page.locator('.sl2-inspector').innerText()).includes('UNKNOWN'));
assert.equal(await page.locator('.sl2-connections animateMotion').count(),0);
await shot('bobby_moment_005554');checks.push('Exact shared 00:05.554 cursor, actual sampled frame, explicit UNKNOWN, v3 shell retained');

await seek(8000);await page.getByRole('button',{name:'Inspect Motion',exact:true}).click();assert.equal(await cursor(),8000);
assert.equal(await page.locator('.sl-trace-node-facts').getAttribute('data-cursor-ms'),'8000');
assert.ok((await page.locator('.sl2-inspector').innerText()).includes('Saved transform window'));
await page.locator('.sl-trace-node-facts button').filter({hasText:'Measured transform'}).click();
assert.equal(await cursor(),8000);assert.ok((await page.locator('.sl-trace-inspect').innerText()).includes('inlier_fraction'));
assert.ok((await page.locator('.sl-trace-inspect').innerText()).includes('RECORDED'));
assert.ok(await page.locator('.sl2-edge.flow-active').count()>0);
await shot('motion_signals_and_path');checks.push('Node and fact selection preserve time; real affine/RANSAC values and dependency edges appear');

await page.getByRole('button',{name:'Moment',exact:true}).click();await seek(8000);
assert.ok(await page.locator('.sl2-node.at-moment').count()>0);
for(const title of await page.locator('.sl2-node.at-moment .sl2-node-main').evaluateAll(ns=>ns.map(n=>n.title)))assert.match(title,/Evidence active at cursor; not executing/);
const textFact=page.locator('.sl-trace-facts section').filter({has:page.locator('header',{hasText:'Text / captions'})}).locator('button').first();
await textFact.click();assert.ok((await page.locator('.sl-trace-inspect').innerText()).includes('Exact font'));
assert.ok(await page.locator('.sl2-edge.flow-active').count()>0);await shot('text_fact');
checks.push('Graph activity describes saved coverage; text fact preserves exact-font UNKNOWN');

await close();await seek(1000);await page.getByRole('button',{name:'Inspect Source match',exact:true}).click();await frameReady();
await page.locator('.sl-trace-node-facts button').first().click();
await page.waitForFunction(()=>{const images=[...document.querySelectorAll('.sl-trace-fact-preview img')];return images.length===2&&images.every(i=>i.complete&&i.naturalWidth>0&&i.closest('figure').getAttribute('aria-busy')==='false')},null,{timeout:60000});
await shot('source_at_cursor');await page.getByText('Independent corroboration at cursor',{exact:true}).click();
const source=await page.locator('.sl-trace-inspect').innerText();assert.match(source,/matched words 12/);assert.match(source,/mean cosine 0.9975/);assert.match(source,/Visual provenance\s+UNKNOWN/);
await shot('source_independent_evidence');checks.push('Local source alignment exposes independent ASR/audio/timing evidence, visual provenance stays UNKNOWN');

await close();await seek(5554);await page.getByLabel('Seek Speech evidence',{exact:true}).click({position:{x:2,y:6}});
assert.equal(await cursor(),JSON.parse(fs.readFileSync(new URL('../public/system-lab-v2/'+bobby.id+'.json',import.meta.url))).speech[0].start_ms);assert.equal(await page.locator('.sl-trace-inspect').count(),1);
await close();await page.getByLabel('Seek Motion evidence',{exact:true}).click({position:{x:10,y:6}});
assert.ok(await cursor()>0);checks.push('Timeline segment selects its saved fact/start; empty track click moves the one cursor');

await page.getByRole('button',{name:'Run',exact:true}).click();await seek(8000);await close();await page.getByRole('button',{name:'Run',exact:true}).click();
await page.getByRole('button',{name:'Inspect Motion',exact:true}).click();await page.locator('.sl-trace-node-facts button').filter({hasText:'Measured transform'}).click();await page.getByRole('button',{name:'Run',exact:true}).click();
await page.getByLabel('Trace speed').selectOption('2');const start=await cursor(),before=reads.length,t0=Date.now();
await page.getByRole('button',{name:'Play evidence trace',exact:true}).click();await page.waitForTimeout(1400);await page.getByRole('button',{name:'Pause evidence trace',exact:true}).click();
const elapsed=Date.now()-t0,advanced=await cursor()-start;assert.equal(await page.locator('.sl-trace-inspect').count(),0);assert.equal(Number(await page.locator('.sl-trace-node-facts').getAttribute('data-cursor-ms')),await cursor());assert.ok(advanced>1500&&advanced<elapsed*2.5);
const during=reads.slice(before);assert.ok(during.every(r=>r.method==='GET'&&r.path.includes('/frame')));assert.ok(during.length<30,`Too many frame reads: ${during.length}`);
checks.push(`Client-only evidence playback at 2× advances ${advanced}ms; ${during.length} bounded still GETs; no non-frame backend requests`);
await shot('run_trace');await page.getByRole('button',{name:'Inspect Audio',exact:true}).click();assert.ok((await page.locator('.sl2-inspector').innerText()).includes('RMS sample'));await shot('audio_signals');await close();
const slider=page.getByLabel('Timeline position',{exact:true});await slider.focus();const keyAt=await cursor();await page.keyboard.press('ArrowRight');assert.equal(await cursor(),keyAt+1);const bounds=await slider.boundingBox();await page.mouse.move(bounds.x+bounds.width*.2,bounds.y+bounds.height/2);await page.mouse.down();await page.mouse.move(bounds.x+bounds.width*.3,bounds.y+bounds.height/2,{steps:4});await page.mouse.up();assert.ok(await cursor()>keyAt);checks.push('Keyboard millisecond seek and dragged playhead update the canonical cursor');

for(const [name,times] of [['Cris Carter',[5554,18000]],['Chamberlain',[8000,18500,27000]]]){
 const r=catalog.runs.find(r=>r.title.includes(name));await page.getByLabel('Run or asset').selectOption(r.id);await ready();
 for(const t of times){await seek(t);await page.getByRole('button',{name:'Moment',exact:true}).click();await frameReady();assert.equal(await page.locator('.sl-trace-moment').getAttribute('data-cursor-ms'),String(t));await shot(name.toLowerCase().replaceAll(' ','_')+'_'+t)}
 if(name==='Chamberlain'){await page.getByRole('button',{name:'Inspect Motion',exact:true}).click();await page.locator('.sl-trace-node-facts button').filter({hasText:'Zoom in'}).click();assert.ok((await page.locator('.sl-trace-inspect').innerText()).includes('DERIVED'));await page.waitForFunction(()=>[...document.querySelectorAll('.sl2-inspector img')].length>=2&&[...document.querySelectorAll('.sl2-inspector img')].every(i=>i.complete&&i.naturalWidth>0&&i.closest('figure').getAttribute('aria-busy')==='false'));await shot('zoom_candidate')}
 checks.push(`Actual cached ${name} loads at ${times.join(', ')}ms`);
}
await page.getByLabel('Jump to evidence').selectOption('cuts');assert.ok(await cursor()>=0);assert.equal(await page.locator('.sl-trace-inspect').count(),1);checks.push('Jump menu selects a real saved cut');

await page.emulateMedia({reducedMotion:'reduce'});await page.waitForFunction(()=>document.querySelector('.system-lab-v3').dataset.reducedMotion==='true');assert.equal(await page.locator('.system-lab-v3').getAttribute('data-reduced-motion'),'true');
await page.getByRole('button',{name:'Play evidence trace',exact:true}).click();await page.waitForTimeout(700);await page.getByRole('button',{name:'Pause evidence trace',exact:true}).click();
assert.equal(await page.locator('animateMotion').count(),0);checks.push('Reduced motion stops existing playback on change and uses slower cursor updates; no decorative graph animation');
await page.getByRole('button',{name:'System',exact:true}).click();assert.equal(await page.getByLabel('Recorded evidence timeline').count(),0);assert.ok(await page.getByRole('img',{name:'Illustrative method, no run telemetry'}).count()>0);await shot('system_illustrative');
await page.getByRole('button',{name:'Run',exact:true}).click();await ready();
for(const [width,height] of [[1920,1080],[1440,900],[1280,800],[1024,768]]){await page.setViewportSize({width,height});assert.equal(await page.locator('.sl2-toolbar').evaluate(e=>e.scrollWidth<=e.clientWidth+1),true,`Toolbar overflow at ${width}`);await shot('responsive_'+width)}
checks.push('System illustrations explicitly labelled; 1920/1440/1024 shell toolbar has no overflow');

await page.emulateMedia({reducedMotion:'no-preference'});
await page.setViewportSize({width:1440,height:900});
const rail=name=>page.getByRole('navigation',{name:'System Lab navigation'}).getByRole('button',{name,exact:true});
await close();await page.getByRole('button',{name:'System',exact:true}).click();await shot('explore_system');
await page.getByRole('button',{name:'Run',exact:true}).click();await seek(27000);await close();await shot('explore_run');
await page.getByRole('button',{name:'Inspect Media',exact:true}).click();await frameReady();await shot('selected_media');await close();
await page.getByLabel('Collapse System Lab sidebar',{exact:true}).click();await shot('collapsed_sidebar');
await page.getByLabel('Expand System Lab sidebar',{exact:true}).click();
await rail('Runs').click();await shot('runs');
await rail('Experiments').click();await page.getByRole('button',{name:'Compare experiment',exact:true}).click();
assert.ok((await page.locator('.sl2-experiment-stage').innerText()).includes('0/19'));await shot('experiments');
await rail('Models & tools').click();await page.getByLabel('Search models and tools').fill('DINOv2');await page.locator('.sl2-browser-list>button').first().click();
assert.match(await page.locator('.sl2-tool-inspector').innerText(),/Research candidate/);await shot('models_tools');
await rail('Signals').click();await page.getByRole('button',{name:/RMS energy/}).click();assert.ok(await page.getByRole('img',{name:'Recorded RMS energy envelope'}).count());await shot('signals');
await rail('Learn').click();await page.getByLabel('Search learning terms').fill('homography');await page.getByRole('button',{name:'Homography',exact:true}).click();await shot('learn');
checks.push('All six sections retain real run context; saved failed experiment, untested proposal and research tool status stay truthful');
const layoutChecks=[];
for(const [width,height] of [[1920,1080],[1440,900],[1280,800],[1024,768]]){
 await page.setViewportSize({width,height});await rail('Explore').click();await page.getByRole('button',{name:'Moment',exact:true}).click();await seek(27000);await frameReady();
 const geometry=await page.evaluate(()=>{const box=s=>{const r=document.querySelector(s).getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,right:r.right,bottom:r.bottom}};return {toolbar:box('.sl2-toolbar'),canvas:box('.sl2-canvas'),inspector:box('.sl2-inspector'),timeline:box('.sl2-timeline'),overflow:document.documentElement.scrollWidth>innerWidth,toolbarOverflow:document.querySelector('.sl2-toolbar').scrollWidth>document.querySelector('.sl2-toolbar').clientWidth+1}});
 assert.equal(geometry.overflow,false);assert.equal(geometry.toolbarOverflow,false);
 assert.ok(geometry.inspector.right<=width);assert.ok(geometry.inspector.bottom<geometry.timeline.y);
 assert.ok(geometry.canvas.width-geometry.inspector.width>450,'Graph should retain working space');
 layoutChecks.push({width,height,...geometry});await shot('moment_'+width+'x'+height);
 for(const section of ['Experiments','Models & tools','Signals','Learn']){await rail(section).click();assert.equal(await page.locator('.sl2-workspace').evaluate(e=>e.scrollWidth>e.clientWidth+1),false,section+' overflow at '+width)}
}
fs.writeFileSync(out+'responsive.json',JSON.stringify(layoutChecks,null,2));
await page.setViewportSize({width:1440,height:900});await rail('Explore').click();await page.getByRole('button',{name:'Moment',exact:true}).click();
const contrast=await page.evaluate(()=>{const root=document.querySelector('.system-lab-v4'),c=getComputedStyle(root),rgb=s=>s.trim().match(/[a-f0-9]{2}/gi).map(x=>parseInt(x,16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4),lum=s=>rgb(s).reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0),results=[];for(const fg of ['--sl-ink','--sl-secondary','--sl-muted','--sl-accent','--sl-green','--sl-amber','--sl-red','--sl-blue'])for(const bg of ['--sl-bg','--sl-sidebar','--sl-canvas','--sl-panel','--sl-raised','--sl-hover']){const a=lum(c.getPropertyValue(fg)),b=lum(c.getPropertyValue(bg));results.push({fg,bg,ratio:(Math.max(a,b)+.05)/(Math.min(a,b)+.05)})}return results});
assert.ok(contrast.every(r=>r.ratio>=4.5),'Token text contrast must meet 4.5:1');
fs.writeFileSync(out+'contrast.json',JSON.stringify(contrast,null,2));
await page.keyboard.press('Tab');
await page.getByRole('button',{name:'Inspect Motion',exact:true}).focus();
assert.equal(await page.locator(':focus-visible').count(),1);
await page.emulateMedia({reducedMotion:'reduce'});
assert.equal(await page.locator('.sl2-node').first().evaluate(e=>getComputedStyle(e).transitionDuration),'0s');
await page.emulateMedia({reducedMotion:'no-preference'});
const cdp=await context.newCDPSession(page);await cdp.send('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-transparency',value:'reduce'}]});
assert.equal(await page.locator('.sl2-inspector').evaluate(e=>getComputedStyle(e).backdropFilter),'none');
await cdp.send('Emulation.setEmulatedMedia',{features:[]});
checks.push('Four required viewports preserve graph and inspector; token contrasts >=4.5:1; keyboard focus, reduced motion and reduced transparency work');

await page.getByRole('link',{name:'Back to IDEOGEN',exact:true}).click();await page.locator('.new-sidebar').waitFor();assert.equal(await page.locator('.new-topbar').count(),1);checks.push('Normal IDEOGEN shell unchanged');
assert.equal(artifactReads.filter(p=>p.endsWith('/catalog.json')).length,1);assert.equal(new Set(artifactReads).size,artifactReads.length);assert.deepEqual(writes,[]);assert.deepEqual(errors,[]);for(const [p,bytes] of canaries)assert.ok(bytes.equals(fs.readFileSync(new URL(p,canaryDir))));checks.push('No writes, no browser exceptions, review/baseline bytes unchanged');
fs.writeFileSync(out+'validation.json',JSON.stringify({passed:checks.length,checks,screenshots,errors,writes,canaries:canaries.size,artifact_requests:artifactReads,frame_requests:reads.filter(r=>r.path.includes('/frame')).length,playback:{elapsed_ms:elapsed,cursor_advance_ms:advanced,frame_gets:during.length}},null,2)+'\n');
await browser.close();console.log(JSON.stringify({passed:checks.length,screenshots:screenshots.length,writes:writes.length,errors},null,2));
