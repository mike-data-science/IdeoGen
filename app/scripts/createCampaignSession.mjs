/** Run manually: sign in in the opened browser, then confirm in this terminal. */
import { chromium } from 'playwright'
import fs from 'node:fs/promises'
import path from 'node:path'
import os from 'node:os'
import { fileURLToPath } from 'node:url'
import { createInterface } from 'node:readline/promises'

const args=process.argv.slice(2)
if(args.includes('--help')) {
  process.stdout.write('Usage: node app/scripts/createCampaignSession.mjs [--state /private/path/campaign-session.json]\nManual login only. Never paste passwords or cookies into chat.\n')
  process.exit(0)
}
if(args.length && !(args.length===2 && args[0]==='--state'))throw new Error('Use --help for supported arguments.')
const target=path.resolve(args[1] || process.env.IDEOGEN_CAMPAIGN_SESSION_FILE || path.join(process.env.IDEOGEN_HOME || path.join(os.homedir(),'.ideogen'),'private','campaign-session.json'))
const repo=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..')
const relative=path.relative(repo,target)
if(!relative.startsWith(`..${path.sep}`) && !path.isAbsolute(relative))throw new Error('Store the session outside the repository.')
const allowed=new Set(['contentrewards.com','www.contentrewards.com','whop.com','www.whop.com'])
const browser=await chromium.launch({headless:false,channel:process.env.PLAYWRIGHT_CHANNEL || (process.platform==='win32'?'msedge':undefined)})
const terminal=createInterface({input:process.stdin,output:process.stdout})
let temporary
try {
  const context=await browser.newContext({acceptDownloads:false})
  const page=await context.newPage()
  await page.goto('https://contentrewards.com/login',{waitUntil:'domcontentloaded'})
  process.stdout.write('Sign in or create the dedicated account directly in the browser. Any campaign enrollment is your manual action.\n')
  const answer=await terminal.question('After login, type SAVE to save this browser session, or press Enter to cancel: ')
  if(answer.trim()!=='SAVE')process.stdout.write('Cancelled; no session was changed.\n')
  else {
    const state=await context.storageState({indexedDB:true})
    state.cookies=state.cookies.filter(cookie=>allowed.has(cookie.domain.replace(/^\./,'')) && (cookie.expires<0 || cookie.expires>Date.now()/1000))
    state.origins=state.origins.filter(origin=>{try{return allowed.has(new URL(origin.origin).hostname)}catch{return false}})
    if(!state.cookies.length)throw new Error('No usable site cookies found. Finish login first; browser-only authentication needs a different adapter.')
    await fs.mkdir(path.dirname(target),{recursive:true,mode:0o700})
    temporary=`${target}.${process.pid}.tmp`
    await fs.writeFile(temporary,JSON.stringify(state),{encoding:'utf8',mode:0o600,flag:'wx'})
    await fs.chmod(temporary,0o600)
    await fs.rename(temporary,target)
    temporary=undefined
    process.stdout.write('Private session saved. The collector still needs to verify access; login alone does not unlock every campaign.\n')
  }
} finally {
  if(temporary)await fs.unlink(temporary).catch(()=>{})
  terminal.close()
  await browser.close()
}
