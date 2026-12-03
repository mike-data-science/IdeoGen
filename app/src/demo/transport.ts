import { demoCampaign, demoCampaigns, demoCaptionPreview, demoEditContext, demoFramingPreview, demoJobs, demoLibrary, demoLifecycle, demoOverview, demoPausePreview, demoResults, demoWords, sampleId, samplePoster, sampleProject, sampleProjects, sampleVideo } from './data'
import type { LoopPlatform } from '../types'

const modeKey = 'ideogen.design-demo.v1'
function initialMode() {
  if (typeof window === 'undefined') return false
  const requested = new URLSearchParams(location.search).get('demo')
  if (requested === '0' || requested === '1') return requested === '1'
  try { const saved = localStorage.getItem(modeKey); if (saved !== null) return saved === '1' } catch { /* URL control remains available. */ }
  return import.meta.env.DEV
}
const enabled = initialMode()
export const isDemoMode = () => enabled
export function setDemoMode(value: boolean) {
  try { localStorage.setItem(modeKey, value ? '1' : '0') } catch { /* Use URL below. */ }
  const url = new URL(location.href)
  url.searchParams.set('demo', value ? '1' : '0')
  location.assign(url.href)
}

const removed = new Set<string>()
const edits = new Map<string, { value: unknown; revision: number }>()
const demoRevision = (key: string) => `"demo-${edits.get(key)?.revision ?? 0}"`
const json = (value: unknown) => new Response(JSON.stringify(value), { headers: { 'Content-Type': 'application/json', 'X-Ideogen-Demo': '1' } })
const blocked = (message = 'Demo mode: no videos are analyzed or rendered. Open a sample project to explore its pre-filled clips.') => new Response(message, { status: 409, headers: { 'X-Ideogen-Demo': '1' } })

/** Isolated design preview transport. Unrecognized API requests NEVER reach a real server. */
export function installDemoTransport() {
  if (!enabled) return
  const original = window.fetch.bind(window)
  window.fetch = async (input, init) => {
    const request = input instanceof Request ? input : null
    const url = new URL(request?.url || String(input), location.href)
    if (url.origin !== location.origin || !url.pathname.startsWith('/api/')) return original(input, init)
    const path = decodeURIComponent(url.pathname.slice(4)), method = (init?.method || request?.method || 'GET').toUpperCase()
    let body: Record<string, unknown> = {}
    try {
      const text = typeof init?.body === 'string' ? init.body : request ? await request.clone().text() : ''
      body = text ? JSON.parse(text) : {}
    } catch { /* Unsupported uploads are rejected without reading their contents. */ }

    const jobMatch = path.match(/^\/jobs\/(demo-[^/]+)(?:\/(.*))?$/)
    if (jobMatch && sampleProject(jobMatch[1]) && !removed.has(jobMatch[1])) {
      const [, id, action = ''] = jobMatch
      const index = Number(body.clip ?? 0)
      if (method === 'GET' && action === 'results') return json(demoResults(id))
      if (method === 'GET' && action === 'lifecycle') return json(demoLifecycle(id))
      if (method === 'GET' && action === 'generation-config') return json({ job_id: id, config: { config_version: 1, captions: { enabled: true, preset_id: 'dylan' }, layout: { clipping_style: 'talking_head' } }, resolved_config: {} })
      if (method === 'POST' && action === 'edit/context') {
        const key = `${id}:${index}`
        return json({ ...demoEditContext(id, index, edits.get(key)?.value), edit_revision: demoRevision(key) })
      }
      if (method === 'POST' && action === 'edit/pause-preview') return json(demoPausePreview(body as Parameters<typeof demoPausePreview>[0]))
      if (method === 'POST' && action === 'edit/framing-preview') return json(demoFramingPreview(body as Parameters<typeof demoFramingPreview>[0]))
      if (method === 'POST' && action === 'edit/caption-preview') return json(demoCaptionPreview(index, body as Parameters<typeof demoCaptionPreview>[1]))
      if (method === 'GET' && /^clips\/\d+\/edit-data$/.test(action)) return json(demoEditContext(id,Number(action.split('/')[1])).edit_timeline)
      if (method === 'PUT' && action === 'edits') {
        const updates = Object.entries(body)
        const key = updates.length === 1 ? `${id}:${updates[0][0]}` : null
        const expected = new Headers(init?.headers ?? request?.headers).get('If-Match')
        if (expected && (!key || expected !== demoRevision(key))) return new Response(null, { status: 412 })
        for (const [clip, value] of updates) {
          const clipKey = `${id}:${clip}`
          edits.set(clipKey, { value, revision: (edits.get(clipKey)?.revision ?? 0) + 1 })
        }
        return json({ ok: true, demo: true, edit_revision: key ? demoRevision(key) : undefined })
      }
      if (method === 'POST' && /^clips\/\d+\/feedback$/.test(action)) return json({ ok: true, feedback: { ...body, demo: true } })
      if (method === 'DELETE' && !action) { removed.add(id); return json({ ok: true, demo: true }) }
      return blocked()
    }
    if (method !== 'GET') return blocked()
    if (path === '/campaign-discovery/settings') return json({ enabled:false, interval_hours:8, sources:['https://contentrewards.com/c/discover'], max_detail_pages_per_run:20, updated_at:null, next_due_at:null, worker_running:false })
    if (path === '/campaign-discovery/status') return json({ enabled:false, interval_hours:8, sources:['https://contentrewards.com/c/discover'], running:false, run_in_progress:false, worker_running:false, automatic_worker_enabled:false, last_checked_at:null, next_due_at:null, is_due:false, counts:{ total_campaigns:0, active_campaigns:0, verified_rules:0, access_required:0, summary_only:0, changed_recently:0 }, last_run:null, demo:true })
    if (path === '/campaign-discovery/campaigns' || /^\/campaign-discovery\/campaigns\/[^/]+\/history$/.test(path)) return json({ items:[], total:0, demo:true })
    if (path === '/jobs') return json(demoJobs().filter(job => !removed.has(job.id)))
    if (path === '/setup') return json({ has_gemini_key: false, onboarded: true })
    if (path.includes('/styles')) return json({ styles: [], profiles: [] })
    if (path === '/campaigns') return json(demoCampaigns())
    if (/^\/campaigns\/demo-/.test(path)) return json(demoCampaign(path.split('/')[2]))
    const social = path.match(/^\/loop\/(instagram|youtube|tiktok)\/(overview|status)$/)
    if (social) return json(social[2] === 'overview' ? demoOverview(social[1] as LoopPlatform) : { connected: true, username: 'ideogen_demo' })
    if (path === '/instagram/status') return json({ connected: true, username: 'ideogen_demo' })
    if (path === '/video-intelligence/library') return json(demoLibrary())
    const source = path.match(/^\/video-intelligence\/library\/(demo-[^/]+)(?:\/(.*))?$/)
    if (source && sampleProject(source[1])) {
      const [, id, section = ''] = source
      if (!section) return json(demoLibrary().items.find(item => item.identity_id === id))
      if (section === 'transcript') return json({ job_id: id, artifact: 'demo', media_url: sampleVideo(id, true), segments: demoWords(0).reduce<Array<{ start_s: number; end_s: number; speaker: string; text: string }>>((rows, word, i) => { if (i % 10 === 0) rows.push({ start_s: word.start, end_s: word.end, speaker: 'Sample speaker', text: word.word }); else { rows[rows.length - 1].text += ' ' + word.word; rows[rows.length - 1].end_s = word.end } return rows }, []) })
      if (section === 'shorts' || section === 'reference-shorts') return json({ schema_version: 'reference_short_overlay_v1', identity_id: id, shorts: [] })
      if (section === 'analysis-status') return json({ status: 'completed', analysis_state: 'complete', job_id: id, current_stage: null, progress: 1, error_summary: null, evidence: { media: true, transcript: true, diarization: false, audio: false, source_analysis: false, story: false, visual: false } })
      if (section === 'intelligence') return json({ schema_version: 'source_intelligence_runs_v1', source_identity_id: id, status: { status: 'completed', analysis_state: 'complete', job_id: id, current_stage: null, progress: 1, error_summary: null, evidence: null }, summary_origin: 'cached_evidence', summary: [{ label: 'Sample source overview', items: [{ label: 'Content', value: sampleProject(id)!.title, evidence_class: 'generated', confidence: null, source: 'Design demo', method: 'Pre-filled sample', artifact: null, inspect: 'Transcript' }] }], limitations: ['Illustrative sample data. No source analysis was performed.'], retry_supported: false, runs: [] })
      if (section === 'story') return json({ status: 'demo', job_id: id, semantic_units: [], story_segments: [], hooks: [], payoff_relationships: [] })
      if (section === 'visual' || section === 'audio') return json({ job_id: id, artifacts: [], groups: [] })
    }
    if (path === '/video-intelligence/creators') return json({ schema_version: 'creator_catalog_list_v1', creators: [], items: [], count: 0 })
    if (path === '/video-intelligence/research-activity') return json({ total: 0, active_count: 0, items: [], limit: 20, offset: 0 })
    if (path === '/video-intelligence/review/queue') return json({ items: [], count: 0, total: 0 })
    // System Lab already contains bundled snapshots; preserve those actual local fixtures.
    if (path.startsWith('/system-lab/')) {
      const catalog = await original('/system-lab-v2/catalog.json').then(response => response.json())
      if (path.endsWith('/catalog') || path === '/system-lab/catalog') return json(catalog)
      const run = path.match(/\/runs\/([^/]+)$/)
      if (run) { const response = await original(`/system-lab-v2/${encodeURIComponent(run[1])}.json`); if (response.ok) return response }
    }
    return blocked('This research panel is not populated in the design demo. The sample projects, clips, editor, calendar, campaigns and analytics are available. No backend request was sent.')
  }
}

export const demoFeatured = sampleProjects.map(project => ({ id: sampleId(project.key), image: samplePoster(sampleId(project.key)), title: project.title }))
