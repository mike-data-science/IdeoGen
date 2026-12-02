import { showProjectClips } from './design-system/jobPhases'
import { redesignedUI } from './design-system/redesign'
import { readStudioTab, type StudioTab } from './studioRoutes'
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, listen } from './api'
import type { GenerationConfig, JobResults, PipelineEvent, ProjectLifecycle } from './types'
import { useStudioJobs } from './useStudioJobs'
import Studio from './components/RedesignedStudio'
import { readIntelligenceRoute } from './components/videoIntelligenceRoute'
import ProjectClips from './components/ProjectClips'
import ProjectLifecycleDetail from './components/ProjectLifecycleDetail'
import ClipDetails from './components/ClipDetails'
import ClipEditor from './components/ClipEditor'
import { CatalogPage } from './templates/CatalogPage'
import { TemplateShell } from './templates/TemplateShell'
import { GamingSplitTemplate } from './templates/GamingSplitTemplate'
import type { StepNumber, TemplateId } from './templates/types'
import './templates/templates.css'
import './styles.css'

type View = 'boot' | 'studio' | 'project-detail' | 'project' | 'clip-details' | 'clip-editor' | 'designs' | 'template-catalog' | 'template-shell'

export default function App() {
  const [view, setView] = useState<View>('boot')
  const [studioLandingTab, setStudioLandingTab] = useState<StudioTab>('home')
  const [activeTemplateId, setActiveTemplateId] = useState<TemplateId>('stream-reframe')
  const [activeTemplateStep, setActiveTemplateStep] = useState<StepNumber>(1)
  const { jobs, jobsLoading, jobsError, refreshJobs } = useStudioJobs()
  const [activeJob, setActiveJob] = useState<string | null>(null)
  const [results, setResults] = useState<JobResults | null>(null)
  const [lifecycle, setLifecycle] = useState<ProjectLifecycle | null>(null)
  const [selectedClip, setSelectedClip] = useState(0)
  const [stages, setStages] = useState<Record<string, { fraction: number; message: string }>>({})
  const [activeStage, setActiveStage] = useState<string | null>(null)
  const [running, setRunning] = useState(false)
  const [runError, setRunError] = useState<string | null>(null)
  
  const unlistenRef = useRef<(() => void) | null>(null)
  const activeJobRef = useRef<string | null>(null)
  const pendingJobOpen = useRef(0)
  activeJobRef.current = activeJob

  useEffect(() => {
    if (view === 'studio') void refreshJobs()
  }, [view, refreshJobs])

  useEffect(() => {
    if (!redesignedUI || !window.location.hash.startsWith('#project/')) setView('studio')
    refreshJobs()
  }, [refreshJobs])

  // Social feedback loops: opportunistic sync on launch + hourly while open
  useEffect(() => {
    const kick = () => {
      // System Lab, Pages Tree, and Designs showcase must not trigger the app-wide acquisition sync.
      if (/^#\/?(?:system-lab|pages|designs|opus)(?:[/?]|$)/.test(window.location.hash)) return
      ;(['instagram', 'youtube', 'tiktok'] as const).forEach((p) => {
        api
          .loopStatus(p)
          .then((s) => (s.connected && !/^#\/?system-lab(?:[/?]|$)/.test(window.location.hash) ? api.loopSync(p) : null))
          .catch(() => null)
      })
    }
    kick()
    const timer = window.setInterval(kick, 60 * 60 * 1000)
    return () => window.clearInterval(timer)
  }, [])

  useEffect(() => {
    let disposed = false
    listen<PipelineEvent>('pipeline-event', ({ payload }: any) => {
      // Background research queue jobs shouldn't hijack the Studio UI
      if (payload.source === 'research_queue') return
      if (redesignedUI && payload.job_id && activeJobRef.current && payload.job_id !== activeJobRef.current
        && window.location.hash.startsWith('#project/')) {
        if (payload.event === 'result') void refreshJobs()
        return
      }

      if (payload.event === 'job' && payload.job_id) {
        setActiveJob(payload.job_id)
        setActiveStage(null)
        setResults(null)
      } else if (payload.event === 'progress' && payload.stage) {
        if (!payload.job_id || !activeJobRef.current || payload.job_id === activeJobRef.current) {
          if (payload.job_id && !activeJobRef.current) {
            setActiveJob(payload.job_id)
          }
          setActiveStage(payload.stage)
          setStages((prev) => ({
            ...prev,
            [payload.stage!]: {
              fraction: payload.fraction ?? -1,
              message: payload.message ?? ''
            }
          }))
        }
      } else if (payload.event === 'result') {
        setRunning(false)
        refreshJobs()
        const targetJobId = payload.job_id || activeJobRef.current
        if (payload.ok && targetJobId) {
          api.jobResults(targetJobId).then((r) => {
            setResults(r)
            setView('project')
          })
        } else if (!payload.ok) {
          setRunError(String(payload.error ?? 'Pipeline failed'))
        }
      } else if (payload.event === 'exited') {
        setRunning(false)
        setRunError('The pipeline exited unexpectedly. Resume the job to continue from its last checkpoint.')
      }
    }).then((un) => {
      if (disposed) un()
      else unlistenRef.current = un
    })
    return () => {
      disposed = true
      unlistenRef.current?.()
    }
  }, [refreshJobs])

  const startRun = useCallback(
    async (source: string, llm: string, geminiModel: string, captions: string, asrModel: string, captionColor: string = 'white', generationConfig?: GenerationConfig) => {
      setRunning(true)
      setRunError(null)
      setStages({})
      setActiveStage(null)
      setResults(null)
      setActiveJob(null)
      try {
        const res = await api.runJob(source, llm, geminiModel, captions, asrModel, captionColor, generationConfig)
        if (res && (res as any).job_id) {
          setActiveJob((res as any).job_id)
          await refreshJobs()
        }
      } catch (err: any) {
        setRunning(false)
        setRunError(err.message || 'Failed to start job')
        return false
      }
      return true
    },
    [refreshJobs]
  )

  const startUpload = useCallback(
    async (file: File, llm: string, geminiModel: string, captions: string, asrModel: string, generationConfig?: GenerationConfig) => {
      setRunning(true)
      setRunError(null)
      setStages({})
      setActiveStage(null)
      setResults(null)
      setActiveJob(null)
      try {
        const res = await api.uploadVideo(file, llm, geminiModel, captions, asrModel, generationConfig)
        if (res && (res as any).job_id) {
          setActiveJob((res as any).job_id)
          await refreshJobs()
        }
      } catch (err: any) {
        setRunning(false)
        setRunError(err.message || 'Upload failed')
        return false
      }
      return true
    },
    [refreshJobs]
  )

  const openJob = useCallback(async (jobId: string, replaceHistory = false, requested?: 'lifecycle' | 'clips', clipTarget?: { index: number; mode: 'review' | 'edit' }) => {
    const fromHash = window.location.hash
    const request = ++pendingJobOpen.current
    try {
      const [r, detail] = await Promise.all([api.jobResults(jobId), api.jobLifecycle(jobId)])
      if (request !== pendingJobOpen.current || window.location.hash !== fromHash) return
      setActiveJob(jobId)
      setResults(r)
      setLifecycle(detail)
      const completed = redesignedUI ? showProjectClips(detail.status, detail.rendered, requested) : detail.status === 'done' || detail.rendered
      const validClip = clipTarget && r.render?.outputs.some(output => output.clip === clipTarget.index) ? clipTarget : undefined
      const destination = validClip ? `clip/${validClip.index}/${validClip.mode}` : completed ? 'clips' : 'lifecycle'
      window.history[replaceHistory ? 'replaceState' : 'pushState'](null, '', `#project/${encodeURIComponent(jobId)}/${destination}`)
      if (validClip) setSelectedClip(validClip.index)
      setView(validClip ? validClip.mode === 'edit' ? 'clip-editor' : 'clip-details' : completed ? 'project' : 'project-detail')
    } catch (error) {
      if (request !== pendingJobOpen.current || window.location.hash !== fromHash) return
      setRunError('This project could not be opened. Check the project list and try again.')
      window.history.replaceState(null, '', '#dashboard')
      setStudioLandingTab('home')
      setView('studio')
    }
  }, [])

  useEffect(() => {
    if (view !== 'project-detail' || !lifecycle || ['failed', 'done'].includes(lifecycle.status)) return
    const jobId = lifecycle.job_id
    let stopped = false
    const timer = window.setTimeout(async () => {
      try {
        const latest = await api.jobLifecycle(jobId)
        const ready = latest.status === 'done' || (!redesignedUI && latest.rendered)
        const latestResults = ready ? await api.jobResults(jobId) : null
        if (stopped) return
        if (latestResults) setResults(latestResults)
        setLifecycle(latest)
      } catch {
        if (!stopped) setLifecycle((previous) => previous?.job_id === jobId ? { ...previous } : previous)
      }
    }, 2500)
    return () => { stopped = true; window.clearTimeout(timer) }
  }, [view, lifecycle])

  useEffect(() => {
    const openFromHash = () => {
      const templateMatch = window.location.hash.match(/^#template\/([^/]+)(?:\/([1-5]))?$/)
      if (templateMatch) {
        setActiveTemplateId(templateMatch[1] as TemplateId)
        setActiveTemplateStep(templateMatch[2] ? (parseInt(templateMatch[2], 10) as StepNumber) : 1)
        setView('template-shell')
        return
      }
      if (/^#\/?(?:templates|catalog)(?:[/?]|$)/.test(window.location.hash)) {
        setView('template-catalog')
        return
      }
      if (/^#\/?(?:designs|opus)(?:[/?]|$)/.test(window.location.hash)) {
        setView('template-catalog')
        return
      }
      const studioTab = readStudioTab(window.location.hash)
      if (studioTab || readIntelligenceRoute(window.location.hash)) {
        setStudioLandingTab(studioTab || 'video_intelligence')
        setView('studio')
        return
      }
      const match = window.location.hash.match(/^#project\/([^/]+)(?:\/(lifecycle|clips)|\/clip\/(\d+)\/(review|edit))?$/)
      if (match) void openJob(decodeURIComponent(match[1]), true, match[2] as 'lifecycle' | 'clips' | undefined,
        match[3] ? { index: Number(match[3]), mode: match[4] as 'review' | 'edit' } : undefined)
    }
    openFromHash()
    window.addEventListener('popstate', openFromHash)
    window.addEventListener('hashchange', openFromHash)
    return () => { window.removeEventListener('popstate', openFromHash); window.removeEventListener('hashchange', openFromHash) }
  }, [openJob])

  const deleteProjects = useCallback(async (jobIds: string[]) => {
    for (const jobId of jobIds) await api.deleteJob(jobId)
    if (activeJob && jobIds.includes(activeJob)) {
      setActiveJob(null)
      setLifecycle(null)
      setResults(null)
      setView('studio')
    }
    await refreshJobs()
  }, [activeJob, refreshJobs])

  if (view === 'boot') {
    return (
      <div className="boot" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', padding: '20px', textAlign: 'center' }}>
        {runError ? (
          <div style={{ color: 'var(--red)' }}>
            <p style={{ fontWeight: 'bold', marginBottom: '8px' }}>Error</p>
            <p>{runError}</p>
          </div>
        ) : (
          <p style={{ color: 'var(--faint)' }}>Loading...</p>
        )}
      </div>
    )
  }

  if (view === 'project' && results) {
    return <ProjectClips
      results={results}
      projectCount={jobs.length}
      lifecycle={lifecycle}
      onBack={() => { window.location.hash = '#clips'; setView('studio') }}
      onCreateClips={() => { window.location.hash = '#dashboard'; setStudioLandingTab('home'); setView('studio') }}
      onOpenClipDetails={(clipIndex) => { setSelectedClip(clipIndex); window.history.pushState(null, '', `#project/${encodeURIComponent(results.job_id)}/clip/${clipIndex}/review`); setView('clip-details') }}
      onEditClip={(clipIndex) => { setSelectedClip(clipIndex); window.history.pushState(null, '', `#project/${encodeURIComponent(results.job_id)}/clip/${clipIndex}/edit`); setView('clip-editor') }}
      onOpenAnalytics={() => { window.location.hash = '#analytics' }}
      onOpenCampaigns={() => { window.location.hash = '#campaigns' }}
    />
  }

  if (view === 'project-detail' && lifecycle) {
    return <ProjectLifecycleDetail
      lifecycle={lifecycle}
      activeJobId={activeJob}
      activeStage={activeStage}
      liveStages={stages}
      onRetry={() => setLifecycle(current => current ? { ...current, status: 'running', error: null } : current)}
      onBack={() => { window.location.hash = '#clips'; setView('studio') }}
      onCompleted={() => { window.history.replaceState(null, '', `#project/${encodeURIComponent(lifecycle.job_id)}/clips`); setView('project') }}
      onDelete={async () => {
        await deleteProjects([lifecycle.job_id])
      }}
    />
  }

  if (view === 'clip-details' && results) {
    return <ClipDetails
      key={`${results.job_id}:${selectedClip}`}
      results={results}
      clipIndex={selectedClip}
      onBack={() => { window.history.pushState(null, '', `#project/${encodeURIComponent(results.job_id)}/clips`); setView('project') }}
      onEdit={() => { window.history.pushState(null, '', `#project/${encodeURIComponent(results.job_id)}/clip/${selectedClip}/edit`); setView('clip-editor') }}
    />
  }

  if (view === 'clip-editor' && results) {
    return (
      <div className="clip-editor-page">
        <ClipEditor
          key={`${results.job_id}:${selectedClip}`}
          jobId={results.job_id}
          clipIndex={selectedClip}
          onClose={() => {
            window.history.pushState(null, '', `#project/${encodeURIComponent(results.job_id)}/clip/${selectedClip}/review`)
            setView('clip-details')
          }}
          onRendered={() => { void api.jobResults(results.job_id).then(setResults) }}
        />
      </div>
    )
  }

  if (view === 'designs' || view === 'template-catalog') {
    return (
      <CatalogPage
        projectCount={jobs.length}
        proofJobId={jobs.find(job => job.status === 'done' && job.clip_count > 0)?.id}
        onSelectTemplate={(templateId) => {
          setActiveTemplateId(templateId as TemplateId)
          setActiveTemplateStep(1)
          window.location.hash = `#template/${templateId}/1`
          setView('template-shell')
        }}
      />
    )
  }

  if (view === 'template-shell') {
    if (activeTemplateId === 'stream-reframe' && activeTemplateStep > 1) {
      return <GamingSplitTemplate
        onBrowse={() => { window.location.hash = '#templates'; setView('template-catalog') }}
        onOpenProject={async (jobId) => { await openJob(jobId); void refreshJobs() }}
      />
    }
    return (
      <TemplateShell
        key={activeTemplateId}
        templateId={activeTemplateId}
        initialStep={activeTemplateStep}
        onNavigateToCatalog={() => {
          window.location.hash = '#templates'
          setView('template-catalog')
        }}
        onReturnToStudio={() => {
          window.history.pushState(null, '', window.location.pathname + window.location.search)
          setView('studio')
        }}
      />
    )
  }

  return (
    <Studio
      initialTab={studioLandingTab}
      onTabChange={setStudioLandingTab}
      jobs={jobs}
      jobsLoading={jobsLoading}
      jobsError={jobsError}
      onRefreshJobs={refreshJobs}
      running={running}
      stages={stages}
      activeJobId={activeJob}
      activeStage={activeStage}
      error={runError}
      onRun={startRun}
      onUpload={startUpload}
      onOpenJob={openJob}
      onDeleteJobs={deleteProjects}
    />
  )
}
