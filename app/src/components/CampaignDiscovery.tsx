import { useCallback, useEffect, useRef, useState } from 'react'
import { isDemoMode } from '../demo/transport'
import './CampaignDiscovery.css'

type Campaign = {
  id: string; campaign_id?: string; title: string; source?: string; source_url?: string; url?: string
  status?: string; rules_status?: string; rules_text?: string | null; rules_hash?: string | null
  first_seen?: string; last_seen?: string; last_checked?: string; last_checked_at?: string
  first_seen_at?: string; verified_rules_at?: string
  summary?:string
  last_access_mode?:string
  observed_details?:{sections?:Record<string,string>;coverage?:string}
  error?: string | null; last_error?: string | null
}
type Revision = { id?: string | number; rules_text?: string; source_quote?: string; source_url?: string; extracted_at?: string; created_at?: string; rules_hash?: string }
type Settings = { enabled: boolean; interval_hours: number; sources: string[]; next_due_at?: string | null }
type Status = { worker_running?: boolean; run_in_progress?: boolean; running?: boolean; last_checked_at?: string | null; next_due_at?: string | null; counts?: Record<string, number>; last_run?: { status?: string; error?: string; errors?: unknown[] }; runtime_error?: string | null; session?:{state:string;last_issue?:string|null} }

function when(value?: string | null) {
  if (!value) return 'Not yet'
  const date=new Date(value)
  return Number.isNaN(date.getTime()) ? 'Unknown' : date.toLocaleString()
}
function safeLink(value?: string) {
  try { const url=new URL(value || ''); return url.protocol==='https:' && !url.username && !url.password ? url.href : undefined } catch { return undefined }
}
function label(value?: string) {
  if (value==='access_required') return 'Access required'
  if (value==='verified' || value==='available') return 'Rules collected'
  if (value==='summary_only') return 'Full rules unavailable'
  if (value==='pending') return 'Details pending'
  return value?.replaceAll('_',' ') || 'Not checked'
}
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response=await fetch(`/api/campaign-discovery/${path}`,init)
  if (!response.ok) throw new Error(response.status===409 ? 'A collection is already running, or live collection is unavailable in this preview.' : 'Could not complete this request. Check the source URLs and try again.')
  return response.json()
}

export default function CampaignDiscovery() {
  const [items,setItems]=useState<Campaign[]>([])
  const [status,setStatus]=useState<Status>({})
  const [settings,setSettings]=useState<Settings>({enabled:false,interval_hours:8,sources:[]})
  const [enabled,setEnabled]=useState(false)
  const [sources,setSources]=useState('')
  const [settingsOpen,setSettingsOpen]=useState(false)
  const [loading,setLoading]=useState(true)
  const [busy,setBusy]=useState(false)
  const [saving,setSaving]=useState(false)
  const [error,setError]=useState('')
  const [query,setQuery]=useState('')
  const [selected,setSelected]=useState<Campaign | null>(null)
  const [history,setHistory]=useState<Revision[]>([])
  const [historyLoading,setHistoryLoading]=useState(false)
  const [historyError,setHistoryError]=useState('')
  const mounted=useRef(false)
  const selectionRequest=useRef(0)
  const initialized=useRef(false)
  const refresh=useCallback(async () => {
    try {
      const [state,list,config]=await Promise.all([request<Status>('status'),request<{items:Campaign[]}>('campaigns'),request<Settings>('settings')])
      if (!mounted.current) return
      setStatus(state); setItems(list.items || []); setSettings(config)
      setBusy(Boolean(state.run_in_progress || state.running))
      setSelected(previous=>previous ? (list.items || []).find(item=>item.id===previous.id) || previous : null)
      if (!initialized.current) { setEnabled(config.enabled); setSources(config.sources.join('\n')); initialized.current=true }
      setError('')
    } catch (err) { if (mounted.current) setError(err instanceof Error ? err.message : 'Could not load campaigns.') }
    finally { if (mounted.current) setLoading(false) }
  },[])
  useEffect(()=>{ mounted.current=true; void refresh(); return()=>{mounted.current=false} },[refresh])
  useEffect(()=>{
    if (!busy && !(settings.enabled && status.worker_running)) return
    const timer=setInterval(()=>void refresh(),busy ? 3000 : 30000)
    return()=>clearInterval(timer)
  },[busy,settings.enabled,status.worker_running,refresh])

  async function collect() {
    if (busy || isDemoMode()) return
    setBusy(true); setError('')
    try { await request('run',{method:'POST'}); await refresh() }
    catch (err) { if (mounted.current) { setBusy(false); setError(err instanceof Error ? err.message : 'Collection could not start.') } }
  }
  async function save() {
    setSaving(true); setError('')
    try {
      const config=await request<Settings>('settings',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({enabled,interval_hours:8,sources:sources.split('\n').map(value=>value.trim()).filter(Boolean)})})
      if (mounted.current) { setSettings(config); setSettingsOpen(false); await refresh() }
    } catch (err) { if (mounted.current) setError(err instanceof Error ? err.message : 'Could not save settings.') }
    finally { if (mounted.current) setSaving(false) }
  }
  async function open(item: Campaign) {
    const token=++selectionRequest.current
    setSelected(item); setHistory([]); setHistoryError(''); setHistoryLoading(true)
    try {
      const result=await request<{items:Revision[]}>(`campaigns/${encodeURIComponent(item.id)}/history`)
      if (mounted.current && token===selectionRequest.current) setHistory(result.items || [])
    } catch { if (mounted.current && token===selectionRequest.current) setHistoryError('Could not load rule history. Try opening the campaign again.') }
    finally { if (mounted.current && token===selectionRequest.current) setHistoryLoading(false) }
  }
  const visible=items.filter(item=>`${item.title} ${item.source || ''}`.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()))
  const latestKnown=selected?.rules_text || history[0]?.rules_text || history[0]?.source_quote
  const busyNow=busy || status.run_in_progress
  const accountState=status.session?.last_issue==='reauth_required' ? 'Sign in again to refresh the saved session' : ({not_configured:'Public pages · no account session',missing:'Account session file is missing',invalid:'Account session needs to be saved again',expired:'Account session has expired',browser_storage_only:'This login needs a browser connector',available_unverified:'Saved account session loaded · access unverified'}[status.session?.state || 'not_configured'] || 'Account session unavailable')

  return <div className="campaign-discovery">
    <header className="cd-heading"><div><h1>Discover campaigns</h1><p>New opportunities. Clear briefs. Changes worth knowing.</p></div><div className="cd-actions">
      <button type="button" onClick={()=>setSettingsOpen(value=>!value)} aria-expanded={settingsOpen}>Collection settings</button>
      <button type="button" className="cd-primary" onClick={()=>void collect()} disabled={busyNow || loading || isDemoMode()}>{busyNow ? 'Checking campaigns…' : 'Check now'}</button>
    </div></header>
    <div className="cd-health"><span><i className={status.worker_running && settings.enabled ? 'on' : ''}/>{status.worker_running && settings.enabled ? 'Automatic checks every 8 hours' : settings.enabled ? 'Schedule saved · automatic worker is offline' : 'Automatic checks are off'}</span><span>Last check: {when(status.last_checked_at)}</span><span>Next: {status.worker_running && settings.enabled ? when(status.next_due_at) : 'When automatic checks are running'}</span></div>
    <p className="cd-muted" role="status">{accountState}. Campaign membership is checked separately from login.</p>
    {error && <p role="alert" className="cd-error">{error}<button onClick={()=>void refresh()}>Retry</button></p>}
    {status.runtime_error && <p className="cd-error" role="status">{status.runtime_error}</p>}
    {status.last_run?.status && ['blocked','partial','error','interrupted'].includes(status.last_run.status) && <p className="cd-error" role="status">Last collection: {status.last_run.status.replaceAll('_',' ')}. Some sources could not be checked. Previously collected briefs are preserved.</p>}
    {settingsOpen && <section className="cd-settings"><h2>Collection settings</h2><label className="cd-switch"><input type="checkbox" checked={enabled} onChange={event=>setEnabled(event.target.checked)} disabled={isDemoMode()}/>Check automatically, three times a day</label><label>Discovery pages or campaign links<textarea value={sources} onChange={event=>setSources(event.target.value)} rows={4} placeholder="https://contentrewards.com/c/discover" disabled={isDemoMode()}/></label><p>One URL per line. Only supported sources are collected. A saved session can read what its account is allowed to access; membership gates remain explicit.</p><p>Automatic collection needs the worker running on your VM.</p><button className="cd-primary" onClick={()=>void save()} disabled={saving || busyNow || isDemoMode()}>{saving?'Saving…':'Save settings'}</button></section>}
    <div className="cd-toolbar"><label><span className="cd-sr-only">Search campaigns</span><input type="search" placeholder="Find a campaign" value={query} onChange={event=>setQuery(event.target.value)}/></label><span>{visible.length} opportunities</span></div>
    {loading ? <p role="status" className="cd-empty">Loading campaigns…</p> : visible.length ? <div className="cd-grid">{visible.map(item=><button key={item.id} className={`cd-card ${selected?.id===item.id?'selected':''}`} onClick={()=>void open(item)}><span className="cd-source">{item.source || 'Content Rewards'}</span><h2>{item.title || 'Campaign'}</h2><span className={`cd-badge ${item.rules_status==='access_required'?'locked':''}`}>{label(item.rules_status)}</span><small>Checked {when(item.last_checked || item.last_checked_at)}</small></button>)}</div> : <section className="cd-empty"><h2>{query ? 'No matching campaigns' : 'Your next opportunity starts here'}</h2><p>{query ? 'Try a different name.' : 'Check the public campaign sources to build your list. Some briefs require access before their rules are visible.'}</p></section>}
    {selected && <section className="cd-detail"><header><div><span className="cd-source">Campaign brief</span><h2>{selected.title}</h2></div><button aria-label="Close campaign details" onClick={()=>{++selectionRequest.current;setSelected(null)}}>Close</button></header>
      {selected.summary && <p className="cd-campaign-summary">{selected.summary}</p>}
      <div className="cd-detail-actions"><span className="cd-badge">{label(selected.rules_status)}</span>{safeLink(selected.source_url || selected.url) && <a href={safeLink(selected.source_url || selected.url)} target="_blank" rel="noreferrer">Open campaign ↗</a>}</div>
      {selected.rules_status==='access_required' && <p className="cd-access-note">The full requirements need access on the campaign website. Public descriptions are not a complete brief.</p>}
      {(selected.error || selected.last_error) && <p className="cd-access-note">The latest check could not confirm this brief. Previously collected rules, if shown, may be outdated.</p>}
      <p className="cd-muted">First seen: {when(selected.first_seen_at || selected.first_seen)} · Last verified rules: {when(selected.verified_rules_at)}</p>
      <p className="cd-muted">Last detail check: {selected.last_access_mode==='saved_session'?'saved account session':'public access'}. A collected brief does not confirm eligibility to submit.</p>
      {selected.observed_details?.sections && Object.keys(selected.observed_details.sections).length>0 && <details><summary>Collected page sections</summary><p className="cd-muted">{selected.observed_details.coverage}</p>{Object.entries(selected.observed_details.sections).map(([heading,text])=><article className="cd-revision" key={heading}><b>{heading}</b><pre>{text}</pre></article>)}</details>}
      {latestKnown ? <><h3>{selected.rules_status!=='verified' && selected.rules_status!=='available'?'Last collected rules':'Collected rules'}</h3><pre>{latestKnown}</pre><p className="cd-muted">Check the live brief before creating or submitting a clip.</p></> : <p className="cd-muted">No complete rules have been collected for this campaign yet.</p>}
      <details><summary>Rule history · {history.length} versions</summary>{historyLoading ? <p>Loading history…</p> : historyError ? <p role="alert">{historyError}</p> : history.length ? history.map((revision,index)=><article className="cd-revision" key={revision.id || revision.rules_hash || index}><b>{when(revision.extracted_at || revision.created_at)}</b><pre>{revision.rules_text || revision.source_quote || 'No rule text recorded.'}</pre></article>) : <p>No collected rule revisions yet.</p>}</details>
    </section>}
    <p className="cd-footnote">A missing listing does not confirm that a campaign has closed. Collection covers accessible pages and never joins campaigns automatically.</p>
  </div>
}
