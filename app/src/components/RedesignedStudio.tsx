import { phaseForStage } from '../design-system/jobPhases'
import { redesignedUI } from '../design-system/redesign'
import { readStudioTab, studioTabHash, type StudioTab } from '../studioRoutes'
import VideoIntelligenceCollections from './VideoIntelligenceCollections'
import VideoIntelligenceLegacyRoute from './VideoIntelligenceLegacyRoute'
import VideoIntelligenceResearchActivity from './VideoIntelligenceResearchActivity'
import VideoIntelligenceLearning from './VideoIntelligenceLearning'
import VideoIntelligenceDiscover from './VideoIntelligenceDiscover'
import { lazy, Suspense, useEffect, useState, useRef } from 'react'
import type { JobSummary, LoopOverview, LoopPlatform } from '../types'
import type { GenerationConfig } from '../types'
import { api } from '../api'
import { isDemoMode } from '../demo/transport'
import { DEFAULT_CAPTION_PRESET } from '../creativePresets'
import CreativeSetup from './CreativeSetupV2'
import SocialLoopPanel from './SocialLoopPanel'
import IgModal from './IgModal'
import KeyModal from './KeyModal'
import VideoIntelligenceLibrary from './VideoIntelligenceLibrary'
import VideoIntelligenceSource from './VideoIntelligenceSource'
import VideoIntelligenceReview from './VideoIntelligenceReview'
import { CompareSourceChooser } from './VideoIntelligenceCompare'
import { intelligenceHash, readIntelligenceRoute } from './videoIntelligenceRoute'
import type { IntelligenceSection, IntelligenceRoute } from './videoIntelligenceRoute'
import ClipsShowcase from './ClipsShowcase'
import PageTree from './PageTree'
import Campaigns from './Campaigns'
import { WorkspaceCalendar, WorkspaceHeading } from './WorkspacePanels'
import StudioSidebarLayout from './StudioSidebar'
import { DashboardStories } from './DashboardStories'
import '../styles/appTheme.css'
import '../styles/media-gallery.css'
import '../styles/studio-shell.css'
import './ProjectGallery.css'

const SystemLab = lazy(() => import('./SystemLab'))

interface Props {
  initialTab?: StudioTab
  onTabChange: (tab: StudioTab) => void
  jobs: JobSummary[]
  jobsLoading?: boolean
  jobsError?: string | null
  onRefreshJobs?: () => void
  running: boolean
  error: string | null
  stages: Record<string, { fraction: number; message: string }>
  activeJobId: string | null
  activeStage: string | null
  onRun: (source: string, llm: string, geminiModel: string, captions: string, asrModel: string, captionColor: string, generationConfig: GenerationConfig) => void | Promise<unknown>
  onUpload: (file: File, llm: string, geminiModel: string, captions: string, asrModel: string, generationConfig: GenerationConfig) => void | Promise<unknown>
  onOpenJob: (id: string) => void
  onDeleteJobs: (ids: string[]) => Promise<void>
}

export default function RedesignedStudio({
  jobs,
  jobsLoading = false,
  jobsError = null,
  onRefreshJobs,
  running,
  error,
  stages,
  activeJobId,
  activeStage,
  initialTab,
  onTabChange,
  onRun,
  onUpload,
  onOpenJob,
  onDeleteJobs
}: Props) {
  const [tab, setTab] = useState<StudioTab>(initialTab || 'home')
  const [intelligenceRoute, setIntelligenceRoute] = useState<IntelligenceRoute>({ section: 'library', identityId: null })
  const urlInputRef = useRef<HTMLInputElement>(null)
  const fileUploadRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    const syncRoute = (fromNavigation = false) => {
      const workspaceTab = readStudioTab(window.location.hash)
      if (workspaceTab && (window.location.hash || fromNavigation)) {
        setTab(workspaceTab)
        onTabChange(workspaceTab)
        return
      }
      let route = readIntelligenceRoute(window.location.hash)
      if (!route) return
      if (route.section === 'legacy' && route.legacy?.destination) {
        window.history.replaceState(window.history.state, '', route.legacy.destination)
        route = readIntelligenceRoute(route.legacy.destination)!
      }
      if (!['invalid', 'legacy'].includes(route.section)) {
        const canonical = intelligenceHash(
          route.section,
          route.section === 'collections' ? route.collectionId || null : route.section === 'creator' ? route.creatorId || null : route.identityId,
          route.shortId,
          {
            mode: route.reviewMode,
            panel: route.backupPanel ? 'backups' : undefined,
            a: route.shortA,
            b: route.shortB,
            intake: route.intakeId,
            view: route.collectionView,
            item: route.collectionItem
          }
        )
        if (canonical !== window.location.hash) window.history.replaceState(window.history.state, '', canonical)
      }
      setIntelligenceRoute(route)
      setTab('video_intelligence')
      onTabChange('video_intelligence')
    }
    syncRoute()
    const onNavigation = () => {
      setShowCreativeSetup(false)
      setPendingFile(null)
      syncRoute(true)
    }
    window.addEventListener('hashchange', onNavigation)
    window.addEventListener('popstate', onNavigation)
    return () => {
      window.removeEventListener('hashchange', onNavigation)
      window.removeEventListener('popstate', onNavigation)
    }
  }, [onTabChange])

  const openIntelligence = (section: IntelligenceSection, identityId: string | null = null, shortId?: string, review = false) => {
    const hash = intelligenceHash(section, identityId, shortId)
    if (hash !== window.location.hash) {
      window.history.pushState({ viShortReturn: shortId ? window.location.hash : null, viReviewReturn: review }, '', hash)
    }
    setIntelligenceRoute(
      section === 'collections'
        ? { section, identityId: null, collectionId: identityId || undefined }
        : section === 'creator'
        ? { section, identityId: null, creatorId: identityId || undefined }
        : { section, identityId, shortId }
    )
  }

  const [source, setSource] = useState('')
  const [showCreativeSetup, setShowCreativeSetup] = useState(false)
  const [pendingFile, setPendingFile] = useState<File | null>(null)
  const [search, setSearch] = useState('')
  const [filterPreset, setFilterPreset] = useState<ProjectFilter>('all')
  const [sortOrder, setSortOrder] = useState<'newest' | 'oldest'>('newest')
  const [selectingProjects, setSelectingProjects] = useState(false)
  const [selectedProjectIds, setSelectedProjectIds] = useState<Set<string>>(new Set())
  const [loopOverviews, setLoopOverviews] = useState<Partial<Record<LoopPlatform, LoopOverview>>>({})
  const [showKeyModal, setShowKeyModal] = useState(false)
  const [showIgModal, setShowIgModal] = useState(false)
  const [connectModalPlatform, setConnectModalPlatform] = useState<'youtube' | 'tiktok' | null>(null)
  const [connectChannelInput, setConnectChannelInput] = useState('')
  const [connectChannelBusy, setConnectChannelBusy] = useState(false)
  const [connectChannelMsg, setConnectChannelMsg] = useState<string | null>(null)

  const loadIntegrationStatuses = async () => {
    ;(['instagram', 'youtube', 'tiktok'] as LoopPlatform[]).forEach((p) => {
      api.loopOverview(p).then((ov) => setLoopOverviews((prev) => ({ ...prev, [p]: ov }))).catch(() => null)
    })
  }

  useEffect(() => {
    if (tab === 'integrations' || tab === 'analytics') void loadIntegrationStatuses()
  }, [tab])

  const submit = () => {
    if (source.trim()) {
      setShowCreativeSetup(true)
    }
  }

  const beginUpload = (file: File) => {
    setPendingFile(file)
    setShowCreativeSetup(true)
  }

  const processWithSetup = async (generationConfig: GenerationConfig) => {
    if (pendingFile) {
      const submitted = await onUpload(pendingFile, 'ollama', 'gemini-3.7-flash', generationConfig.captions?.preset_id || DEFAULT_CAPTION_PRESET, 'large-v3-turbo', generationConfig)
      if (submitted === false) return
      setPendingFile(null)
    } else {
      const submitted = await onRun(
        source.trim(),
        'ollama',
        'gemini-3.7-flash',
        generationConfig.captions?.preset_id || DEFAULT_CAPTION_PRESET,
        'large-v3-turbo',
        String(generationConfig.captions?.fill || 'white'),
        generationConfig
      )
      if (submitted === false) return
    }
    setShowCreativeSetup(false)
  }

  const toggleProject = (id: string) =>
    setSelectedProjectIds((current) => {
      const next = new Set(current)
      next.has(id) ? next.delete(id) : next.add(id)
      return next
    })

  const deleteSelectedProjects = async () => {
    const ids = [...selectedProjectIds]
    if (!ids.length || !confirm(`Delete ${ids.length} selected project${ids.length === 1 ? '' : 's'}? This cannot be undone.`)) return
    try {
      await onDeleteJobs(ids)
      setSelectedProjectIds(new Set())
      setSelectingProjects(false)
    } catch (deleteError) {
      alert(deleteError instanceof Error ? deleteError.message : 'Could not delete selected projects.')
    }
  }

  const handleNav = (target: string) => {
    if (target === 'templates') {
      window.location.hash = '#templates'
      return
    }
    if (target === 'home' || target === 'dashboard') {
      setTab('home')
      onTabChange('home')
      window.location.hash = '#dashboard'
      return
    }
    if (target === 'video_intelligence') {
      window.location.hash = intelligenceHash('library')
      return
    }
    const hash = studioTabHash(target)
    if (hash) window.location.hash = hash
  }

  const handleNewVideo = () => {
    if (tab !== 'home') {
      setTab('home')
      onTabChange('home')
      window.location.hash = '#dashboard'
    }
    setTimeout(() => {
      urlInputRef.current?.focus()
    }, 50)
  }

  if (showCreativeSetup) {
    return (
      <CreativeSetup
        source={source}
        file={pendingFile}
        requestError={error}
        onSourceChange={setSource}
        onBack={() => {
          setShowCreativeSetup(false)
          setPendingFile(null)
        }}
        onProcess={processWithSetup}
      />
    )
  }

  const filteredDashboardJobs = jobs
    .filter((job) => matchesProjectFilter(job, filterPreset) && (job.title || '').toLowerCase().includes(search.trim().toLowerCase()))
    .sort((a, b) => {
      const order = (a.created_at ?? 0) - (b.created_at ?? 0) || a.id.localeCompare(b.id)
      return sortOrder === 'newest' ? -order : order
    })

  return (
    <StudioSidebarLayout
      currentTab={tab}
      projectCount={jobs.length}
      running={running}
      onNavigate={handleNav}
      onNewVideo={handleNewVideo}
      onRefreshJobs={onRefreshJobs}
      jobsLoading={jobsLoading}
    >
      {/* ========================================================================= */}
      {/* 2. MAIN APPLICATION VIEWPORT                                              */}
      {/* ========================================================================= */}
      <main className={`app-main-viewport ${tab === 'system_lab' ? 'viewport-full-width' : ''}`}>
        {/* ======================================================================= */}
        {/* DASHBOARD VIEW: COMPACT SOURCE LAUNCHER + REAL RECENT PROJECTS          */}
        {/* ======================================================================= */}
        {tab === 'home' && (
          <div className="studio-dashboard">
            {running && (
              <div className="studio-banner is-running" role="status">
                <span>◌ Generating clips… Your active project will update in the grid below.</span>
              </div>
            )}

            {error && (
              <div className="studio-banner is-error" role="alert">
                <span>{error}</span>
              </div>
            )}

            {jobsError && (
              <div className="studio-banner is-error" role="alert">
                <span>{jobsError}</span>
                {onRefreshJobs && (
                  <button type="button" className="studio-header-btn" onClick={onRefreshJobs}>
                    Retry
                  </button>
                )}
              </div>
            )}

              <section className="creative-launch-zone" aria-labelledby="creative-launch-title">
                <div className="creative-storm" aria-hidden="true"><span/><span/><i/></div>
                <h1 id="creative-launch-title" className="creative-launch-title">Create <span>clips</span></h1>
              <form
                className="studio-launcher-form"
                aria-label="Create clips"
                onSubmit={(e) => {
                  e.preventDefault()
                  submit()
                }}
              >
                <div className="studio-url-input-wrap">
                  <input
                    ref={urlInputRef}
                    name="video-url"
                    type="url"
                    autoComplete="url"
                    spellCheck={false}
                    aria-label="Video link"
                    className="studio-url-input"
                    value={source}
                    onChange={(e) => setSource(e.target.value)}
                    placeholder="Paste a video link"
                    disabled={running}
                  />
                </div>

                <input
                  ref={fileUploadRef}
                  type="file"
                  accept="video/*"
                  style={{ display: 'none' }}
                  aria-label="Upload video file"
                  onChange={(e) => {
                    const f = e.target.files?.[0]
                    if (f) beginUpload(f)
                    e.currentTarget.value = ''
                  }}
                />
                <button
                  type="button"
                  className="studio-upload-btn"
                  disabled={running}
                  onClick={() => fileUploadRef.current?.click()}
                >
                  Upload
                </button>
                <button
                  type="submit"
                  className="studio-launch-submit"
                  disabled={running || !source.trim()}
                >
                  {running ? 'Processing…' : 'Create'}
                </button>
              </form>
              </section>

            <DashboardStories jobs={filteredDashboardJobs} onOpen={onOpenJob} />

            {/* Recent Projects Near Top with Search, Filter & ProjectGrid */}
            <section className="studio-projects-section" aria-labelledby="dashboard-recent-projects-heading">
              <div className="studio-section-bar">
                <div className="studio-section-title-wrap">
                  <h2 id="dashboard-recent-projects-heading" className="studio-section-title">
                    Recent projects
                  </h2>
                  <span className="studio-section-count">
                    {jobsLoading && jobs.length === 0
                      ? 'Loading projects…'
                      : `${jobs.length} ${jobs.length === 1 ? 'project' : 'projects'}`}
                  </span>
                </div>

                <div className="studio-section-controls">
                  {jobs.length > 0 && (
                    <>
                      <div className="studio-filter-pills" role="group" aria-label="Filter recent projects">
                        {projectFilters.filter(filter => filter.id !== 'clips' && filter.id !== 'full').map(({ id, label }) => (
                          <button
                            key={id}
                            type="button"
                            className="studio-filter-pill"
                            aria-pressed={filterPreset === id}
                            onClick={() => setFilterPreset(id)}
                          >
                            <span>{label}</span>
                            <small>{jobs.filter((job) => matchesProjectFilter(job, id)).length}</small>
                          </button>
                        ))}
                      </div>
                      <input
                        type="search"
                        className="studio-compact-search"
                        aria-label="Search recent projects"
                        placeholder="Search projects…"
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                      />
                    </>
                  )}
                  <button
                    type="button"
                    className="studio-header-btn"
                    onClick={() => handleNav('clips')}
                  >
                    <span>All projects</span>
                    <span aria-hidden="true">→</span>
                  </button>
                </div>
              </div>

              {jobsLoading && !jobs.length ? <p role="status" className="studio-projects-placeholder">Loading your projects…</p>
                : jobsError && !jobs.length ? <p className="studio-projects-placeholder">Your projects could not be loaded. Use Retry above to load them again.</p>
                : !jobs.length ? <p className="studio-empty-projects">Your projects will appear here.</p>
                : <ProjectGrid
                totalJobs={jobs.length}
                jobs={filteredDashboardJobs.slice(0, 6)}
                onOpenJob={onOpenJob}
                stages={stages}
                activeJobId={activeJobId}
                activeStage={activeStage}
                selecting={false}
                selectedIds={selectedProjectIds}
                onToggle={toggleProject}
                onNewProject={handleNewVideo}
                onClearFilters={() => {
                  setSearch('')
                  setFilterPreset('all')
                }}
              />}
            </section>
          </div>
        )}

        {/* ======================================================================= */}
        {/* PROJECTS VIEW: LARGE TITLE + SINGLE UNIFIED TOOLBAR + 16:9 MEDIA GRID   */}
        {/* ======================================================================= */}
        {tab === 'clips' && (
          <section className="projects-page-wrap">
            <WorkspaceHeading title="Projects" description={`${jobs.length} ${jobs.length === 1 ? 'project' : 'projects'} in your workspace`}
              action={<button type="button" className="btn-nav-new-video" onClick={handleNewVideo}>+ New project</button>} />
            <div className="workspace-filter-bar" role="group" aria-label="Filter projects">
              {projectFilters.map(({ id, label }) => (
                <button key={id} type="button" aria-pressed={filterPreset === id} onClick={() => setFilterPreset(id)}>
                  {label}<small>{jobs.filter(job => matchesProjectFilter(job, id)).length}</small>
                </button>
              ))}
            </div>
            <div className="projects-toolbar-bar">
              <div className="toolbar-search-wrap">
                <input type="search" className="toolbar-search-input" aria-label="Search projects" placeholder="Search projects"
                  value={search} onChange={event => setSearch(event.target.value)} />
              </div>
              <select className="workspace-toolbar-select" aria-label="Sort projects" value={sortOrder}
                onChange={event => setSortOrder(event.target.value === 'oldest' ? 'oldest' : 'newest')}>
                <option value="newest">Newest first</option><option value="oldest">Oldest first</option>
              </select>
              <button type="button" className="workspace-select-button" aria-pressed={selectingProjects} onClick={() => {
                setSelectingProjects(value => !value)
                setSelectedProjectIds(new Set())
              }}>{selectingProjects ? 'Cancel selection' : 'Select'}</button>
              {selectingProjects && <button type="button" className="workspace-select-button is-delete" disabled={!selectedProjectIds.size}
                onClick={() => void deleteSelectedProjects()}>Delete{selectedProjectIds.size ? ` (${selectedProjectIds.size})` : ''}</button>}
            </div>
            <ProjectGrid
              totalJobs={jobs.length}
              jobs={jobs.filter(job => matchesProjectFilter(job, filterPreset) && (job.title || '').toLowerCase().includes(search.trim().toLowerCase()))
                .sort((a, b) => sortOrder === 'newest' ? b.id.localeCompare(a.id) : a.id.localeCompare(b.id))}
              onOpenJob={onOpenJob}
              stages={stages}
              activeJobId={activeJobId}
              activeStage={activeStage}
              selecting={selectingProjects}
              selectedIds={selectedProjectIds}
              onToggle={toggleProject}
              onNewProject={handleNewVideo}
              onClearFilters={() => {
                setSearch('')
                setFilterPreset('all')
              }}
            />
          </section>
        )}

        {/* ======================================================================= */}
        {/* SYSTEM LAB VIEW (HOST TO CLIPS SHOWCASE & SYSTEM LAB CONTROLS)          */}
        {/* ======================================================================= */}
        {tab === 'system_lab' && (
          <div className="workspace-system-lab">
            <WorkspaceHeading title="System Lab" description="Inspect timelines, playback, and experimental pipelines." />
            <Suspense fallback={<section role="status" style={{ padding: '40px', color: '#8E8E93', textAlign: 'center' }}>Opening System Lab…</section>}>
              <SystemLab />
            </Suspense>
            <div className="workspace-lab-examples">
              <ClipsShowcase />
            </div>
          </div>
        )}

        {/* ======================================================================= */}
        {/* VIDEO INTELLIGENCE VIEW                                                 */}
        {/* ======================================================================= */}
        {tab === 'video_intelligence' && (
          <div className="workspace-intelligence">
            <p className="vi-sr-only" role="status">
              Video Intelligence · {intelligenceRoute.section}
            </p>
            <nav className="vi-section-nav workspace-intelligence-nav" aria-label="Video Intelligence sections">
              <a href="#video-intelligence/library" aria-current={intelligenceRoute.section === 'library' || intelligenceRoute.section === 'source' ? 'page' : undefined}>
                Library
              </a>
              <a href="#video-intelligence/discover" aria-current={['discover', 'creator', 'activity'].includes(intelligenceRoute.section) ? 'page' : undefined}>
                Discover
              </a>
              <a href="#video-intelligence/analyze" aria-current={intelligenceRoute.section === 'collections' ? 'page' : undefined}>
                Analyze
              </a>
              <a href="#video-intelligence/review" aria-current={intelligenceRoute.section === 'review' ? 'page' : undefined}>
                Review
              </a>
              <a href={intelligenceHash('compare')} aria-current={intelligenceRoute.section === 'compare' ? 'page' : undefined}>
                Compare
              </a>
              <a href={intelligenceHash('learning')} aria-current={intelligenceRoute.section === 'learning' && !intelligenceRoute.identityId ? 'page' : undefined}>
                Learning
              </a>
            </nav>
            {intelligenceRoute.section === 'collections' ? (
              <VideoIntelligenceCollections key={intelligenceRoute.collectionId || 'list'} collectionId={intelligenceRoute.collectionId} />
            ) : intelligenceRoute.section === 'legacy' && intelligenceRoute.legacy ? (
              <VideoIntelligenceLegacyRoute route={intelligenceRoute.legacy} />
            ) : intelligenceRoute.section === 'activity' ? (
              <VideoIntelligenceResearchActivity />
            ) : intelligenceRoute.section === 'intake' ? (
              <VideoIntelligenceLearning key={intelligenceRoute.intakeId} intakeId={intelligenceRoute.intakeId} />
            ) : intelligenceRoute.section === 'invalid' ? (
              <section role="alert">
                <h1>Workspace route not found</h1>
                <a href={intelligenceHash('library')}>Back to Library</a>
              </section>
            ) : ['discover', 'creator'].includes(intelligenceRoute.section) ? (
              <VideoIntelligenceDiscover key={intelligenceRoute.section === 'creator' ? intelligenceRoute.creatorId : 'discover'} creatorId={intelligenceRoute.section === 'creator' ? intelligenceRoute.creatorId || null : null} />
            ) : intelligenceRoute.section === 'review' ? (
              <VideoIntelligenceReview
                observations={intelligenceRoute.reviewMode === 'observations'}
                onOpen={(item) => {
                  if (!item.source_identity) return
                  openIntelligence('short', item.source_identity, item.short_id, true)
                }}
              />
            ) : ['source', 'analyze', 'shorts', 'short', 'compare', 'learning'].includes(intelligenceRoute.section) && intelligenceRoute.identityId ? (
              <VideoIntelligenceSource
                key={intelligenceRoute.identityId}
                section={intelligenceRoute.section as 'source' | 'analyze' | 'shorts' | 'short' | 'compare' | 'learning'}
                shortId={intelligenceRoute.shortId}
                shortA={intelligenceRoute.shortA}
                shortB={intelligenceRoute.shortB}
                identityId={intelligenceRoute.identityId}
                onOpenShort={(shortId) => openIntelligence('short', intelligenceRoute.identityId, shortId)}
                onOpenShorts={() => openIntelligence('shorts', intelligenceRoute.identityId)}
                onOpenSource={() => openIntelligence('source', intelligenceRoute.identityId)}
                onOpenLibrary={() => openIntelligence('library')}
                onOpenAnalysis={(identityId) => openIntelligence('analyze', identityId)}
                onOpenLearning={(sourceId) => {
                  window.location.hash = intelligenceHash('learning', sourceId)
                }}
                onOpenCreator={(creatorId) => openIntelligence('creator', String(creatorId))}
                onOpenProject={onOpenJob}
              />
            ) : intelligenceRoute.section === 'learning' ? (
              <VideoIntelligenceLearning />
            ) : intelligenceRoute.section === 'compare' ? (
              <CompareSourceChooser />
            ) : (
              <VideoIntelligenceLibrary
                onOpenSource={(identityId) => openIntelligence('source', identityId)}
                key={intelligenceRoute.identityId}
                initialIdentityId={intelligenceRoute.identityId}
                onOpenAnalysis={(identityId) => openIntelligence('analyze', identityId)}
                onOpenLearning={(sourceId) => openIntelligence('learning', sourceId)}
                onOpenCreator={(creatorId) => openIntelligence('creator', String(creatorId))}
                onOpenProject={onOpenJob}
              />
            )}
          </div>
        )}

        {/* ======================================================================= */}
        {/* ANALYTICS VIEW                                                          */}
        {/* ======================================================================= */}
        {tab === 'analytics' &&
          (() => {
            const allLinked = Object.values(loopOverviews).flatMap((ov) => ov?.linked ?? [])
            const tracked = allLinked.filter(item => typeof item.metrics?.views === 'number')
            const totalViews = tracked.reduce((sum, r) => sum + (r.metrics?.views ?? 0), 0)
            const connectedCount = Object.values(loopOverviews).filter((ov) => ov?.connected).length
            const fmtCount = (v: number) => (v >= 1_000_000 ? `${(v / 1_000_000).toFixed(1)}M` : v >= 1_000 ? `${(v / 1_000).toFixed(1)}k` : String(v))
            return (
              <section className="workspace-analytics">
                <WorkspaceHeading title={redesignedUI ? 'Performance' : 'Analytics'} description="See how published clips perform across connected channels."
                  action={<a className="workspace-action" href="#integrations">Manage connections ↗</a>} />
                {redesignedUI && !connectedCount && <div className="cz-info"><h2>Connect a channel</h2><p>Connect an account and link published clips to see their performance here.</p><a href="#integrations">Manage connections</a></div>}
                {(!redesignedUI || connectedCount > 0) && <div className="metrics-grid">
                  <Metric label="Total tracked views" value={tracked.length ? fmtCount(totalViews) : '—'} hint={connectedCount ? `Across ${connectedCount} connected platforms` : 'Connect a channel below'} />
                  <Metric label="Clips generated / linked" value={`${jobs.reduce((n, j) => n + (j.clip_count || 0), 0)} / ${allLinked.length}`} hint="Project clips vs linked posts" />
                  <Metric label="Connected platforms" value={`${connectedCount} / 3`} hint="Instagram · YouTube · TikTok" />
                </div>}
                <h2 className="workspace-section-title">Channel performance</h2>
                <SocialLoopPanel onOverviewChange={setLoopOverviews} />
              </section>
            )
          })()}

        {/* ======================================================================= */}
        {/* CAMPAIGNS VIEW                                                          */}
        {/* ======================================================================= */}
        {tab === 'campaigns' && <Campaigns onOpenProject={onOpenJob} />}

        {/* ======================================================================= */}
        {/* INTEGRATIONS & SETTINGS VIEW                                            */}
        {/* ======================================================================= */}
        {tab === 'integrations' && (
          <section className="new-page" style={{ padding: '16px 0', background: 'transparent' }}>
            <WorkspaceHeading title="Integrations" description="Connect social channels and configure creative tools."
              action={<a className="workspace-action" href="#analytics">Open analytics ↗</a>} />
            {showIgModal && <IgModal onClose={() => { setShowIgModal(false); void loadIntegrationStatuses() }} />}
            {showKeyModal && <KeyModal onClose={() => setShowKeyModal(false)} />}
            {connectModalPlatform && (
              <div className="modal-scrim" onClick={() => setConnectModalPlatform(null)}>
                <div className="modal ig-modal" onClick={(e) => e.stopPropagation()} style={{ background: '#101010', borderColor: '#242424', borderRadius: '18px' }}>
                  <header className="modal-head">
                    <p className="audit-kicker">CONNECT {connectModalPlatform.toUpperCase()}</p>
                    <button className="btn-ghost" onClick={() => setConnectModalPlatform(null)}>✕</button>
                  </header>
                  <p className="ig-intro" style={{ color: '#8E8E93' }}>
                    Enter your {connectModalPlatform === 'youtube' ? 'YouTube channel @handle or URL' : 'TikTok @handle or profile URL'} to sync clips and views into Analytics.
                  </p>
                  <div className="ig-form" style={{ marginTop: '16px' }}>
                    <input
                      placeholder={connectModalPlatform === 'youtube' ? '@channel or https://youtube.com/@channel' : '@handle or https://tiktok.com/@handle'}
                      value={connectChannelInput}
                      onChange={(e) => setConnectChannelInput(e.target.value)}
                      className="mono"
                      style={{ background: '#080808', border: '1px solid #242424', color: '#EDEDED', borderRadius: '8px' }}
                      autoFocus
                    />
                    <button
                      className="btn-primary"
                      disabled={connectChannelBusy || !connectChannelInput.trim()}
                      style={{ background: '#FFFFFF', color: '#000000', fontWeight: 700, borderRadius: '9999px' }}
                      onClick={async () => {
                        setConnectChannelBusy(true)
                        setConnectChannelMsg('Connecting…')
                        try {
                          await api.loopConnect(connectModalPlatform, connectChannelInput.trim())
                          setConnectChannelInput('')
                          setConnectModalPlatform(null)
                          setConnectChannelMsg(null)
                          await loadIntegrationStatuses()
                        } catch (err: any) {
                          setConnectChannelMsg(err?.message || String(err))
                        } finally {
                          setConnectChannelBusy(false)
                        }
                      }}
                    >
                      {connectChannelBusy ? 'CONNECTING…' : 'CONNECT'}
                    </button>
                  </div>
                  {connectChannelMsg && <p className="ig-message mono">{connectChannelMsg}</p>}
                </div>
              </div>
            )}
            <section className="workspace-integrations">
            <h2 className="workspace-section-title">Social channels</h2>
            <div className="integration-grid">
              {([
                ['YouTube', '▶', 'Sync YouTube Shorts views and likes into Analytics', 'youtube'],
                ['Instagram', '◎', 'Connect Meta App for Instagram Reels insights', 'instagram'],
                ['TikTok', '♪', 'Sync TikTok video views and engagement stats', 'tiktok']
              ] as const).map(([title, icon, desc, key]) => {
                const ov = loopOverviews[key]
                const isConnected = !!ov?.connected
                return (
                  <div className="integration-card" key={key}>
                    <span>{icon}</span>
                    <h3>{title}</h3>
                    <p>{desc}</p>
                    {isConnected ? (
                      <div className="integration-status">
                        <span style={{ fontSize: '12px', color: '#10b981', fontWeight: 600 }}>✓ Connected as @{ov?.username}</span>
                        <button className="new-secondary" style={{ marginTop: 0 }} onClick={() => handleNav('analytics')}>
                          Open Analytics
                        </button>
                      </div>
                    ) : (
                      <button
                        className="new-secondary"
                        onClick={() => {
                          if (key === 'instagram') setShowIgModal(true)
                          else {
                            setConnectChannelMsg(null)
                            setConnectModalPlatform(key)
                          }
                        }}
                      >
                        Connect
                      </button>
                    )}
                  </div>
                )
              })}
            </div>
            </section>
            <div className="workspace-panel workspace-api-card">
              <div><h2>AI and media tools</h2><p>Configure Gemini and Pexels access.</p></div>
              <button type="button" className="workspace-action" onClick={() => setShowKeyModal(true)}>Configure API keys</button>
            </div>
          </section>
        )}

        {/* ======================================================================= */}
        {/* CALENDAR VIEW                                                           */}
        {/* ======================================================================= */}
        {tab === 'calendar' && <WorkspaceCalendar jobs={jobs} onOpenJob={onOpenJob} />}

        {/* ======================================================================= */}
        {/* PAGE TREE VIEW                                                          */}
        {/* ======================================================================= */}
        {tab === 'pages' && (
          <section className="new-page" style={{ padding: '16px 0', background: 'transparent' }}>
            <PageTree onSelectTab={handleNav} onNavigateHash={hash => { window.location.hash = hash }} />
          </section>
        )}
      </main>
    </StudioSidebarLayout>
  )
}

const projectFilters = [
  { id: 'all', label: 'All projects' },
  { id: 'clips', label: 'With clips' },
  { id: 'full', label: 'Without clips' },
  { id: 'completed', label: 'Ready' },
  { id: 'processing', label: 'In progress' },
  { id: 'failed', label: 'Failed' },
] as const

type ProjectFilter = typeof projectFilters[number]['id']

function matchesProjectFilter(job: JobSummary, filter: ProjectFilter) {
  const ready = job.completed || job.status === 'done'
  switch (filter) {
    case 'clips': return job.clip_count > 0
    case 'full': return job.clip_count === 0
    case 'completed': return Boolean(ready)
    case 'processing': return !ready && job.status !== 'failed'
    case 'failed': return job.status === 'failed'
    default: return true
  }
}

function Metric({ label, value, hint }: { label: string; value: string; hint: string }) {
  return (
    <div className="metric-card">
      <small>{label}</small>
      <strong>{value}</strong>
      <span>{hint}</span>
    </div>
  )
}

function fmtDuration(value?: number | null): string {
  if (!value || value < 1) return ''
  const h = Math.floor(value / 3600)
  const m = Math.floor((value % 3600) / 60)
  const s = Math.floor(value % 60)
  if (h > 0) return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

function ProjectThumbnail({ src, jobId, alt, className }: { src?: string | null; jobId: string; alt: string; className: string }) {
  // Old YouTube imports may store the letterboxed 480px thumbnail even when a sharp 16:9 frame exists.
  const jobPoster = isDemoMode() ? '' : `/api/jobs/${encodeURIComponent(jobId)}/thumbnail`
  const original = src || jobPoster
  const preferred = original.replace(/^(https:\/\/i\.ytimg\.com\/vi\/[^/]+\/)(?:hq|mq|sd)default\.jpg(\?.*)?$/, '$1maxresdefault.jpg$2')
  const [imageSrc, setImageSrc] = useState(preferred)
  useEffect(() => setImageSrc(preferred), [preferred])

  if (!imageSrc) return <div className={className === 'media-card-img' ? 'media-card-image-fallback' : 'project-gallery-image-fallback'}><span aria-hidden="true">▶</span><span>Preview unavailable</span></div>

  return (
    <img
      src={imageSrc}
      alt={alt}
      className={className}
      loading="lazy"
      decoding="async"
      onError={() => {
        setImageSrc(imageSrc === jobPoster ? '' : imageSrc === original ? (redesignedUI ? jobPoster : '') : original)
      }}
      onLoad={(event) => { if (imageSrc !== original && event.currentTarget.naturalWidth < 500) setImageSrc(original) }}
    />
  )
}

function stageLabel(stage?: string | null, pipelineStages: Array<{ id: string; label: string }> = []) {
  if (stage === 'complete') return 'Complete'
  if (stage === 'worker_queued') return 'Waiting for downloader'
  if (stage === 'downloading') return 'Downloading'
  if (stage === 'uploading') return 'Uploading source'
  return pipelineStages.find((item) => item.id === stage)?.label || stage || 'Ready'
}

function ProjectGrid({
  totalJobs = 0,
  jobs,
  onOpenJob,
  stages,
  activeJobId,
  activeStage: liveStageName,
  selecting = false,
  selectedIds = new Set<string>(),
  onToggle,
  onNewProject,
  onClearFilters
}: {
  totalJobs?: number
  jobs: JobSummary[]
  onOpenJob: (id: string) => void
  stages: Record<string, { fraction: number; message: string }>
  activeJobId: string | null
  activeStage: string | null
  selecting?: boolean
  selectedIds?: Set<string>
  onToggle?: (id: string) => void
  onNewProject?: () => void
  onClearFilters?: () => void
}) {
  if (totalJobs === 0) {
    return (
      <div
        style={{
          padding: '60px 24px',
          textAlign: 'center',
          background: 'linear-gradient(180deg, #151515, #0d0d0d)',
          borderRadius: '24px',
          border: '1px solid #282828',
          boxShadow: 'inset 0 1px 0 rgba(255, 255, 255, 0.06), inset 0 -1px 0 rgba(0, 0, 0, 0.4), 0 8px 24px rgba(0, 0, 0, 0.24)',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: '14px',
          maxWidth: '560px',
          margin: '20px auto'
        }}
      >
        <span style={{ fontSize: '32px' }}>📁</span>
        <h3 style={{ fontSize: '20px', fontWeight: 700, color: '#EDEDED', margin: 0 }}>Start your first project</h3>
        <p style={{ fontSize: '14px', color: '#8E8E93', maxWidth: '380px', lineHeight: 1.5, margin: 0 }}>
          Turn a long video into clips, reframe gameplay, or generate tactical football edits.
        </p>
        <button
          type="button"
          onClick={onNewProject}
          style={{
            marginTop: '8px',
            height: '44px',
            padding: '0 24px',
            borderRadius: '9999px',
            background: '#FFFFFF',
            color: '#000000',
            fontWeight: 700,
            fontSize: '14px',
            border: '1px solid #E4E4E7',
            borderBottom: '2px solid #A1A1AA',
            cursor: 'pointer',
            display: 'inline-flex',
            alignItems: 'center',
            gap: '8px'
          }}
        >
          <span>＋</span>
          <span>Create project</span>
        </button>
      </div>
    )
  }

  if (!jobs.length) {
    return (
      <div
        style={{
          padding: '50px 24px',
          textAlign: 'center',
          background: 'linear-gradient(180deg, #151515, #0d0d0d)',
          borderRadius: '24px',
          border: '1px solid #282828',
          boxShadow: 'inset 0 1px 0 rgba(255, 255, 255, 0.06), inset 0 -1px 0 rgba(0, 0, 0, 0.4), 0 8px 24px rgba(0, 0, 0, 0.24)',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: '12px',
          maxWidth: '560px',
          margin: '20px auto'
        }}
      >
        <span style={{ fontSize: '28px' }}>🔍</span>
        <h3 style={{ fontSize: '18px', fontWeight: 700, color: '#EDEDED', margin: 0 }}>No projects match your filters</h3>
        <p style={{ fontSize: '14px', color: '#8E8E93', maxWidth: '380px', lineHeight: 1.5, margin: 0 }}>
          Try adjusting your search query or reset your filters to see all projects.
        </p>
        <button
          type="button"
          onClick={onClearFilters}
          style={{
            marginTop: '8px',
            height: '44px',
            padding: '0 22px',
            borderRadius: '9999px',
            background: '#FFFFFF',
            color: '#000000',
            fontWeight: 700,
            fontSize: '13.5px',
            border: '1px solid #E4E4E7',
            borderBottom: '2px solid #A1A1AA',
            cursor: 'pointer'
          }}
        >
          Clear filters
        </button>
      </div>
    )
  }

  return (
    <div className="project-gallery-grid">
      {jobs.map((job) => {
        const dur = fmtDuration(job.duration_sec)
        const activeStage = job.id === activeJobId && liveStageName ? liveStageName : job.current_stage
        const pipelineStages = job.pipeline_stages || []
        const liveStage = job.id === activeJobId && activeStage ? stages[activeStage] : undefined
        const activeFraction = liveStage?.fraction ?? job.stage_progress
        const completedStages = new Set(job.completed_stages || [])
        const isComplete = job.completed || job.status === 'done'
        const isFailed = job.status === 'failed'
        const isActive = !isComplete && !isFailed
        const statusColor = isComplete ? '#10b981' : isFailed ? '#ef4444' : '#f59e0b'
        const canDelete = !isActive
        const selected = selectedIds.has(job.id)

        return (
          <div
            key={job.id}
            className={`project-gallery-card${selected ? ' is-selected' : ''}`}
            role="button"
            tabIndex={selecting && !canDelete ? -1 : 0}
            title={selecting && !canDelete ? 'Active projects cannot be deleted' : undefined}
            onClick={() => (selecting ? canDelete && onToggle?.(job.id) : onOpenJob(job.id))}
            onKeyDown={(event) => {
              if (event.key === 'Enter' || event.key === ' ') {
                event.preventDefault()
                if (selecting) { if (canDelete) onToggle?.(job.id) } else onOpenJob(job.id)
              }
            }}
            style={{
              cursor: selecting && !canDelete ? 'not-allowed' : undefined,
              opacity: selecting && !canDelete ? 0.6 : 1,
            }}
          >
            <div className="project-gallery-media">
              <ProjectThumbnail src={job.thumbnail_url} jobId={job.id} alt={job.title || 'Project thumbnail'} className="project-gallery-image" />

              {/* Selection Checkmark */}
              {selecting && (
                <span
                  style={{
                    position: 'absolute',
                    zIndex: 2,
                    top: '10px',
                    left: '10px',
                    width: '20px',
                    height: '20px',
                    borderRadius: '50%',
                    background: selected ? '#FFFFFF' : 'rgba(0,0,0,0.7)',
                    border: '1px solid #333',
                    color: selected ? '#000000' : '#888',
                    display: 'grid',
                    placeItems: 'center',
                    fontSize: '12px',
                    fontWeight: 700
                  }}
                >
                  {selected ? '✓' : ''}
                </span>
              )}

            <div className="project-gallery-overlay">
              <p className="project-gallery-meta">
                {dur && <>{dur}<span aria-hidden="true"> · </span></>}
                {job.clip_count ? `${job.clip_count} ${job.clip_count === 1 ? 'clip' : 'clips'}` : isComplete || isFailed ? 'No clips yet' : 'Processing'}
              </p>

              <div className="project-gallery-footer">
                <span className="project-gallery-status" style={{ color: statusColor }}>
                  <span className="project-gallery-status-dot" style={{ background: statusColor }} />
                  {isComplete ? 'Ready' : isFailed ? 'Failed' : redesignedUI ? phaseForStage(activeStage)?.name || 'Processing' : stageLabel(activeStage, pipelineStages)}
                </span>
                <span className="project-gallery-open">{redesignedUI && isFailed ? 'Review failure' : 'Open project'} <span aria-hidden="true">↗</span></span>
              </div>

              {redesignedUI && isFailed && <p className="project-gallery-meta cz-error">{phaseForStage(job.current_stage)?.failure || 'This project stopped before finishing.'}</p>}
              {isActive && !redesignedUI && (
                <div className="project-gallery-progress" style={{ marginTop: '8px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '11px', color: '#dedede', marginBottom: '4px' }}>
                    <span>{liveStage?.message || stageLabel(activeStage, pipelineStages)}</span>
                    {typeof activeFraction === 'number' && activeFraction >= 0 && <b>{Math.round(activeFraction * 100)}%</b>}
                  </div>
                  <div style={{ display: 'flex', gap: '3px', flexWrap: 'wrap' }}>
                    {pipelineStages.map(({ id, label }) => (
                      <span
                        key={id}
                        title={label}
                        style={{
                          width: '6px',
                          height: '6px',
                          borderRadius: '50%',
                          background: completedStages.has(id) ? '#10b981' : activeStage === id ? '#FFFFFF' : '#242424'
                        }}
                      />
                    ))}
                  </div>
                </div>
              )}
            </div>
            </div>
            <h3 className="project-gallery-title">
              {job.title || `Project #${job.id.slice(0, 8)}`}
            </h3>
          </div>
        )
      })}
    </div>
  )
}
