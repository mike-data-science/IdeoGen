import assert from 'node:assert/strict';
import fs from 'node:fs';
import {chromium} from '/tmp/ideogen-ui-test/node_modules/playwright/index.mjs';
const origin=process.env.IDEOGEN_UI_TEST_URL||'http://127.0.0.1:4189';
const frameOrigin=process.env.IDEOGEN_FRAME_TEST_ORIGIN||origin;
const out=new URL('../../artifacts/system_lab_visual_v3/',import.meta.url).pathname;
const catalog=JSON.parse(fs.readFileSync(new URL('../public/system-lab-v2/catalog.json',import.meta.url),'utf8'));
const root=new URL('../../',import.meta.url);
const canaryFiles=['data/dataset_registry/ideogen_dataset/multimodal_observation_reviews_v1.jsonl','data/dataset_registry/ideogen_dataset/calibration_baselines_v1.jsonl',...fs.readdirSync(new URL('../../artifacts/human_validation_calibration_v1/',import.meta.url)).filter(n=>n.endsWith('.timeline_v1_1.json')).map(n=>'artifacts/human_validation_calibration_v1/'+n)];
const canaries=new Map(canaryFiles.map(p=>[p,fs.readFileSync(new URL(p,root))]));
const browser=await chromium.launch({headless:true});
const page=await browser.newPage({viewport:{width:1440,height:1000}});
const errors=[],writes=[],reads=[],checks=[],frameCache=new Map();
page.on('pageerror',e=>errors.push(e.message));
await page.routeWebSocket('**/ws',()=>{});
await page.route('**/api/**',route=>{
 const req=route.request(),url=new URL(req.url());
 if(!['GET','HEAD'].includes(req.method())){writes.push(url.pathname);return route.abort()}
 reads.push(url.pathname);
 if(/^\/api\/dataset\/media\/[a-f0-9]{64}\/frame$/.test(url.pathname)){
  if(!frameCache.has(req.url()))frameCache.set(req.url(),route.fetch({url:frameOrigin+url.pathname+url.search}).then(async r=>({status:r.status(),headers:r.headers(),body:await r.body()})));
  return frameCache.get(req.url()).then(data=>route.fulfill(data));
 }
 return route.fulfill({json:url.pathname.includes('instagram/status')?{connected:false}:[]});
});
const shot=async name=>page.screenshot({path:out+'screenshots/'+name+'.png',animations:'disabled'});
const rail=name=>page.getByRole('navigation',{name:'System Lab navigation'}).getByRole('button',{name,exact:true});
const waitReady=()=>page.waitForFunction(()=>!document.querySelector('.sl2-loading')&&document.querySelectorAll('.sl2-node').length>0);
const close=async()=>{const b=page.getByRole('button',{name:'Close artifact inspector'});if(await b.count())await b.click()};
const seek=async value=>{
 await page.getByLabel('Timeline position',{exact:true}).evaluate((el,v)=>{Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,String(v));el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}))},value);
 await page.waitForFunction(v=>Number(document.querySelector('input[aria-label="Timeline position"]').value)===v,value);
 await page.waitForTimeout(250);
};
const loadedFrames=async(minimum=1)=>page.waitForFunction(n=>{const images=[...document.querySelectorAll('.sl2-inspector img')];return images.length>=n&&images.every(i=>i.complete&&i.naturalWidth>0)},minimum,{timeout:30000});
const measure=()=>page.evaluate(()=>Object.fromEntries(['.sl2-rail','.sl2-toolbar','.sl2-workspace','.sl2-canvas'].map(s=>{const b=document.querySelector(s).getBoundingClientRect();return [s,{width:b.width,height:b.height,x:b.x,y:b.y}]})));

await page.goto(origin+'/#/system-lab');await waitReady();
assert.equal(await page.locator('.new-sidebar,.new-topbar,.sl2-canvas-toolbar').count(),0);
assert.equal(await page.getByRole('main').count(),1);
assert.equal(await page.locator('.sl2-toolbar').count(),1);
assert.equal(await rail('Explore').getAttribute('aria-current'),'page');
assert.equal(await page.locator('.sl2-toolbar').evaluate(e=>e.getBoundingClientRect().top),0);
const expanded=await measure();assert.equal(expanded['.sl2-rail'].width,208);assert.equal(expanded['.sl2-workspace'].width,1232);
await seek(3000);await close();await page.getByRole('button',{name:'Run',exact:true}).click();await page.waitForTimeout(900);await shot('dark_shell');await shot('doublecoverage_run');
checks.push('One unified sidebar, no global header/sidebar, one context toolbar and Explore default');

await page.getByLabel('Collapse System Lab sidebar',{exact:true}).click();
const collapsed=await measure();assert.equal(collapsed['.sl2-rail'].width,62);assert.equal(collapsed['.sl2-workspace'].width,1378);
assert.equal(await page.evaluate(()=>localStorage.getItem('ideogen.systemLab.sidebarCollapsed')),'true');
await shot('collapsed_sidebar');await page.reload();await waitReady();
assert.equal(await page.locator('.sl2-rail').evaluate(e=>e.getBoundingClientRect().width),62);
await page.getByLabel('Expand System Lab sidebar',{exact:true}).click();
checks.push('208/62px sidebar toggle persists locally across reload');

await page.getByRole('link',{name:'Back to IDEOGEN',exact:true}).click();
await page.locator('.new-sidebar').waitFor();assert.equal(await page.locator('.new-topbar').count(),1);
assert.equal(await page.locator('.system-lab-v3').count(),0);
assert.equal(await page.locator('.new-sidebar').evaluate(e=>getComputedStyle(e).backgroundColor),'rgb(255, 255, 255)');
await page.getByRole('button',{name:'Analytics',exact:true}).click();assert.equal(await page.locator('.new-sidebar').count(),1);assert.equal(await page.locator('.new-topbar').count(),1);
await page.getByRole('button',{name:'System Lab',exact:true}).click();await waitReady();
checks.push('Back restores normal product chrome; Analytics retains the original light sidebar/header; System Lab reopens independently');

await page.getByRole('button',{name:'System',exact:true}).click();
assert.equal(await page.getByLabel('Recorded evidence timeline').count(),0);
assert.ok(await page.getByRole('img',{name:'Illustrative method, no run telemetry'}).count()>0);
await page.getByRole('button',{name:'Run',exact:true}).click();await waitReady();
const count=await page.locator('.sl2-node').count();
assert.ok((await page.locator('.sl2-node').allTextContents()).some(t=>t.includes('Executed')));
assert.ok((await page.locator('.sl2-node').allTextContents()).some(t=>t.includes('Cached')));
const source=catalog.runs.find(r=>r.kind==='SOURCE');await page.getByLabel('Run or asset').selectOption(source.id);await waitReady();assert.ok(await page.locator('.sl2-node').count()<count);
const bobby=catalog.runs.find(r=>r.title.includes('Bobby Green'));await page.getByLabel('Run or asset').selectOption(bobby.id);await waitReady();
checks.push('Project/run and System/Run modes retain real artifact selection; historical execution and cached evidence remain distinct');

await seek(3000);await close();await page.getByRole('button',{name:'Inspect Media',exact:true}).click();await loadedFrames();
assert.equal(await page.locator('.sl2-inspector details[open]').count(),0);
assert.equal(await page.locator('.sl2-inspector h2').innerText(),'MEDIA');
const mediaHeight=await page.locator('.sl2-inspector-visual').evaluate(e=>e.getBoundingClientRect().height);assert.ok(mediaHeight>300);
await shot('media_inspector');await close();
await page.getByRole('button',{name:'Inspect Source match',exact:true}).click();await loadedFrames(2);
assert.ok((await page.locator('.sl2-inspector').innerText()).includes('Alignment coverage'));assert.ok((await page.locator('.sl2-inspector').innerText()).includes('UNKNOWN'));
await shot('source_match');await close();
await seek(8000);await close();await page.getByRole('button',{name:'Inspect Motion',exact:true}).click();await loadedFrames(2);
assert.ok((await page.locator('.sl2-inspector').innerText()).includes('Saved transform window'));await shot('motion_inspector');await close();
await page.getByRole('button',{name:'Inspect OCR / captions',exact:true}).click();assert.ok(await page.locator('.sl2-inspector svg rect').count()>0);await shot('ocr_evidence');await close();
checks.push('Media, paired source, motion and OCR inspectors still use real frames/measurements; details are collapsed initially');

await page.getByRole('button',{name:'Moment',exact:true}).click();await seek(18500);
await page.getByRole('complementary',{name:'Moment inspector'}).waitFor();await loadedFrames();
assert.ok((await page.locator('.sl2-inspector').innerText()).includes('AT 00:18.500'));
for(const label of ['Motion','Layout','Source','Audio','Text / captions'])assert.ok((await page.locator('.sl-trace-moment').innerText()).includes(label));
assert.ok(await page.locator('.sl2-node.moment-inactive').count()>0);
assert.equal(await page.locator('.sl2-playhead').count(),1);
assert.equal(await page.locator('.sl2-canvas').evaluate(e=>e.scrollLeft),0);assert.ok((await page.locator('.sl2-inspector').boundingBox()).x>1000);await shot('moment_mode');await close();
await page.getByRole('button',{name:'Seek Speech evidence',exact:true}).hover();await page.getByRole('tooltip').waitFor();
await page.getByRole('button',{name:'Seek Speech evidence',exact:true}).click();assert.equal(await page.getByRole('button',{name:'Moment',exact:true}).getAttribute('aria-pressed'),'true');await close();
checks.push('Moment overview joins saved dimensions at one precise timestamp; timeline tooltip and single playhead seek correctly');

await page.getByRole('button',{name:'Run',exact:true}).click();
const beforeZoom=await page.locator('.sl2-world').getAttribute('style');await page.getByLabel('Zoom in',{exact:true}).click();assert.notEqual(await page.locator('.sl2-world').getAttribute('style'),beforeZoom);await page.getByLabel('Fit pipeline',{exact:true}).click();await page.waitForTimeout(50);
const motion=page.getByRole('button',{name:'Inspect Motion',exact:true});const box=await motion.boundingBox();const beforeDrag=await motion.locator('..').getAttribute('style');await page.mouse.move(box.x+50,box.y+15);await page.mouse.down();await page.mouse.move(box.x+76,box.y+36,{steps:3});await page.mouse.up();assert.notEqual(await motion.locator('..').getAttribute('style'),beforeDrag);
await motion.click();assert.ok(await page.locator('.sl2-node.is-unrelated').count()>0);assert.ok(await page.locator('.sl2-connections .is-related').count()>0);await close();
const edge=page.getByRole('button',{name:/Inspect connection/}).first();await edge.focus();await edge.press('Enter');await page.getByRole('complementary',{name:'Connection inspector'}).waitFor();await close();
await page.getByLabel('Focus pipeline path').selectOption('matching');assert.ok(await page.locator('.sl2-node').count()<count);await page.getByRole('button',{name:'Play evidence trace',exact:true}).click();await page.waitForTimeout(600);assert.ok(Number(await page.getByLabel('Timeline position',{exact:true}).inputValue())>0);await page.getByRole('button',{name:'Pause evidence trace',exact:true}).click();await close();await page.getByLabel('Focus pipeline path').selectOption('all');
await motion.click({button:'right'});await page.getByRole('button',{name:'Open implementation',exact:true}).click();assert.ok(await page.locator('.sl2-proof[open]').count()>0);await close();
checks.push('Existing zoom, drag, path focus, flow playback and keyboard edge inspection work; selected relationships brighten; implementation context action works');

await rail('Runs').click();await shot('runs');await page.getByRole('button',{name:/The REAL Story of What Happened Between Bobby/}).click();await waitReady();assert.equal(await page.getByLabel('Run or asset').inputValue(),bobby.id);
await rail('Experiments').click();await page.getByRole('button',{name:'Compare experiment',exact:true}).click();assert.ok(await page.getByText('Not tested',{exact:true}).count()>0);assert.ok((await page.locator('.sl2-experiment-stage').innerText()).includes('0/19'));await shot('experiments');
await page.getByRole('button',{name:/Explore isolated sandbox/}).click();assert.equal(await page.getByRole('button',{name:'Execution is not enabled'}).isDisabled(),true);await page.getByLabel('Close sandbox foundation').click();
await rail('Models & tools').click();await page.getByLabel('Search models and tools').fill('DINOv2');await page.locator('.sl2-browser-list>button').first().click();assert.ok((await page.locator('.sl2-tool-inspector').innerText()).includes('Research candidate'));await shot('models_tools');
await rail('Signals').click();await page.getByRole('button',{name:/RMS energy/}).click();assert.ok(await page.getByRole('img',{name:'Recorded RMS energy envelope'}).count()>0);await shot('signals');
await page.getByRole('button',{name:/Music probability/}).click();assert.ok((await page.locator('.sl2-signal-inspector').innerText()).includes('No recorded music probability series'));
await rail('Learn').click();await page.getByLabel('Search learning terms').fill('homography');await page.getByRole('button',{name:'Homography',exact:true}).click();assert.equal(await page.locator('.sl2-term-list>button').count(),1);await shot('learn');
checks.push('Runs, experiment comparisons, research status, real Signals and visual Learn share the dark shell without mutating decisions');

await page.getByLabel('Search or command').click();await page.getByLabel('Search commands').fill('Motion');await page.getByRole('dialog').getByRole('button',{name:/Motion/}).first().click();await page.getByRole('complementary',{name:'Artifact inspector'}).waitFor();await close();
await page.goBack();await page.goForward();await page.reload();await page.locator('.sl2-toolbar').waitFor();
await page.emulateMedia({reducedMotion:'reduce'});await rail('Explore').click();await waitReady();await page.getByRole('button',{name:'Play evidence trace',exact:true}).click();assert.equal(await page.locator('animateMotion').count(),0);await page.getByRole('button',{name:'Pause evidence trace'}).click();await close();
checks.push('Command search, Back/Forward, direct reload, visible keyboard focus and reduced motion remain available');

const contrast=await page.evaluate(()=>{
 const root=document.querySelector('.system-lab-v3'),css=getComputedStyle(root);
 const channels=c=>{const h=c.trim().replace('#','');return [0,2,4].map(i=>parseInt(h.slice(i,i+2),16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4)};
 const luminance=c=>{const [r,g,b]=channels(c);return .2126*r+.7152*g+.0722*b};
 const ratio=(a,b)=>{const x=luminance(css.getPropertyValue(a)),y=luminance(css.getPropertyValue(b));return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)};
 return Object.fromEntries(['--sl-ink','--sl-secondary','--sl-muted','--sl-accent','--sl-green','--sl-amber','--sl-red'].map(c=>[c,Math.min(...['--sl-bg','--sl-panel','--sl-raised','--sl-accent-fill'].map(bg=>ratio(c,bg)))]));
});
for(const [token,ratio] of Object.entries(contrast))assert.ok(ratio>=4.5,`${token} contrast ${ratio}`);
const widths=[];
for(const width of [1920,1440,1024]){
 await page.setViewportSize({width,height:1000});
 for(const name of ['Explore','Runs','Experiments','Models & tools','Signals','Learn']){
  await rail(name).click();if(name==='Explore'){await waitReady();await close()}
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false,`document overflow ${name} ${width}`);
  assert.equal(await page.locator('.sl2-workspace').evaluate(e=>e.scrollWidth>e.clientWidth+1),false,`workspace overflow ${name} ${width}`);
 }
 widths.push(width);
}
checks.push('1920/1440/1024 layouts fit; semantic text/status tokens meet 4.5:1 on all main dark surfaces');
for(const [path,data] of canaries)assert.deepEqual(fs.readFileSync(new URL(path,root)),data,path);
assert.deepEqual(errors,[]);assert.deepEqual(writes,[]);assert.equal(await page.locator('video').count(),0);
checks.push('No writes, model/analysis execution, video autoplay or review/prediction changes');
const before=JSON.parse(fs.readFileSync(out+'space_before.json','utf8'));
const beforeWidth=before['.sl2-workspace'].width;
const report={passed:true,checks,scenarios:checks.length,page_errors:errors,mutation_attempts:writes,api_reads:[...new Set(reads)],frame_preview_urls:frameCache.size,frame_source:frameOrigin,viewports:widths,contrast_ratios:contrast,review_prediction_canaries:canaries.size,space:{before,expanded,collapsed,expanded_gain_px:expanded['.sl2-workspace'].width-beforeWidth,expanded_gain_percent:(expanded['.sl2-workspace'].width/beforeWidth-1)*100,collapsed_gain_px:collapsed['.sl2-workspace'].width-beforeWidth}};
fs.writeFileSync(out+'browser_validation.json',JSON.stringify(report,null,2));console.log(JSON.stringify({passed:checks.length,errors,writes,workspace:report.space.expanded_gain_px,contrast},null,2));await browser.close();
