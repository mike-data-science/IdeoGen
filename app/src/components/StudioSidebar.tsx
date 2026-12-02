import React, { useState, useEffect, useRef, useCallback } from 'react'
import type { StudioTab } from '../studioRoutes'
import '../styles/studio-shell.css'
import '../styles/creative-studio.css'

export interface StudioSidebarProps {
  currentTab: StudioTab | string
  projectCount: number
  running?: boolean
  onNavigate: (target: string) => void
  onNewVideo: () => void
  onRefreshJobs?: () => void
  jobsLoading?: boolean
  children: React.ReactNode
}

const STORAGE_COLLAPSED_KEY = 'ideogen.sidebar.collapsed.v2'
const STORAGE_WIDTH_KEY = 'ideogen.sidebar.width.v1'
const MIN_WIDTH = 240
const MAX_WIDTH = 336
const DEFAULT_WIDTH = 280
const CORE_NAV = new Set(['home','clips','templates','campaigns'])

function readSavedCollapsed(): boolean {
  try {
    return localStorage.getItem(STORAGE_COLLAPSED_KEY) !== '0'
  } catch {
    return true
  }
}

function readSavedWidth(): number {
  try {
    const raw = Number(localStorage.getItem(STORAGE_WIDTH_KEY))
    if (Number.isFinite(raw) && raw >= MIN_WIDTH && raw <= MAX_WIDTH) return Math.round(raw)
  } catch {
    // ignore storage errors
  }
  return DEFAULT_WIDTH
}

interface NavItemDef {
  id: string
  label: string
  badge?: number
  icon: React.ReactNode
}

const NAV_GROUPS: Array<{ label: string; items: Omit<NavItemDef, 'badge'>[] }> = [
  {
    label: 'Create',
    items: [
      {
        id: 'home',
        label: 'Dashboard',
        icon: (
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1Z" />
          </svg>
        ),
      },
      {
        id: 'clips',
        label: 'Projects',
        icon: (
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z" />
          </svg>
        ),
      },
      {
        id: 'templates',
        label: 'Templates',
        icon: (
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <rect x="3" y="3" width="18" height="18" rx="2" />
            <path d="M3 9h18" />
            <path d="M9 21V9" />
          </svg>
        ),
      },
      {
        id: 'video_intelligence',
        label: 'Video Intelligence',
        icon: (
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <polygon points="23 7 16 12 23 17 23 7" />
            <rect x="1" y="5" width="15" height="14" rx="2" ry="2" />
          </svg>
        ),
      },
    ],
  },
  {
    label: 'Publish & Track',
    items: [
      {
        id: 'calendar',
        label: 'Calendar',
        icon: (
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <rect x="3" y="4" width="18" height="18" rx="2" ry="2" />
            <line x1="16" y1="2" x2="16" y2="6" />
            <line x1="8" y1="2" x2="8" y2="6" />
            <line x1="3" y1="10" x2="21" y2="10" />
          </svg>
        ),
      },
      {
        id: 'analytics',
        label: 'Analytics',
        icon: (
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <line x1="18" y1="20" x2="18" y2="10" />
            <line x1="12" y1="20" x2="12" y2="4" />
            <line x1="6" y1="20" x2="6" y2="14" />
          </svg>
        ),
      },
      {
        id: 'campaigns',
        label: 'Campaigns',
        icon: (
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <circle cx="12" cy="12" r="10" />
            <circle cx="12" cy="12" r="6" />
            <circle cx="12" cy="12" r="2" />
          </svg>
        ),
      },
      {
        id: 'integrations',
        label: 'Integrations',
        icon: (
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" />
            <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" />
          </svg>
        ),
      },
    ],
  },
  {
    label: 'System',
    items: [
      {
        id: 'system_lab',
        label: 'System Lab',
        icon: (
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M10 2v7.31" />
            <path d="M14 9.3V1.99" />
            <path d="M8.5 2h7" />
            <path d="M14 9.3a6.5 6.5 0 1 1-4 0" />
          </svg>
        ),
      },
      {
        id: 'pages',
        label: 'Page Tree',
        icon: (
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <circle cx="18" cy="5" r="3" />
            <circle cx="6" cy="12" r="3" />
            <circle cx="18" cy="19" r="3" />
            <line x1="8.59" y1="13.51" x2="15.42" y2="17.49" />
            <line x1="15.41" y1="6.51" x2="8.59" y2="10.49" />
          </svg>
        ),
      },
    ],
  },
]

const TAB_LABELS: Record<string, string> = {
  home: 'Dashboard',
  dashboard: 'Dashboard',
  clips: 'Projects',
  projects: 'Projects',
  templates: 'Templates',
  video_intelligence: 'Video Intelligence',
  calendar: 'Calendar',
  analytics: 'Analytics',
  campaigns: 'Campaigns',
  integrations: 'Integrations',
  system_lab: 'System Lab',
  pages: 'Page Tree',
}

export const StudioSidebarLayout: React.FC<StudioSidebarProps> = ({
  currentTab,
  projectCount,
  running = false,
  onNavigate,
  onNewVideo,
  onRefreshJobs,
  jobsLoading = false,
  children,
}) => {
  const [collapsed, setCollapsed] = useState<boolean>(readSavedCollapsed)
  const [width, setWidth] = useState<number>(readSavedWidth)
  const [resizing, setResizing] = useState<boolean>(false)
  const [mobileOpen, setMobileOpen] = useState<boolean>(false)
  const [moreOpen,setMoreOpen]=useState(false)
  const moreRef=useRef<HTMLDivElement>(null)
  const moreTriggerRef=useRef<HTMLButtonElement>(null)
  useEffect(()=>{
    if(!moreOpen)return
    moreRef.current?.querySelector<HTMLElement>('.studio-more-panel button')?.focus()
    const outside=(event:PointerEvent)=>{if(!moreRef.current?.contains(event.target as Node))setMoreOpen(false)}
    const escape=(event:KeyboardEvent)=>{if(event.key==='Escape'){setMoreOpen(false);moreTriggerRef.current?.focus()}}
    document.addEventListener('pointerdown',outside);document.addEventListener('keydown',escape)
    return()=>{document.removeEventListener('pointerdown',outside);document.removeEventListener('keydown',escape)}
  },[moreOpen])
  useEffect(()=>{setMoreOpen(false)},[collapsed,mobileOpen])

  const mobileTriggerRef = useRef<HTMLButtonElement>(null)
  const mobileCloseBtnRef = useRef<HTMLButtonElement>(null)
  const mobileDrawerRef = useRef<HTMLElement>(null)
  const wasMobileOpenRef = useRef<boolean>(false)

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_COLLAPSED_KEY, collapsed ? '1' : '0')
    } catch {
      // ignore storage errors
    }
  }, [collapsed])

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_WIDTH_KEY, String(width))
    } catch {
      // ignore storage errors
    }
  }, [width])

  // Focus management & Escape close for mobile drawer
  useEffect(() => {
    if (mobileOpen) {
      wasMobileOpenRef.current = true
      mobileCloseBtnRef.current?.focus()
      const previousOverflow = document.body.style.overflow
      document.body.style.overflow = 'hidden'
      const onKeyDown = (event: KeyboardEvent) => {
        if (event.key === 'Escape') {
          event.preventDefault()
          setMobileOpen(false)
        }
        if (event.key === 'Tab') {
          const controls = mobileDrawerRef.current?.querySelectorAll<HTMLElement>('button:not(:disabled), a[href], [tabindex="0"]')
          if (!controls?.length) return
          const first = controls[0], last = controls[controls.length - 1]
          if (event.shiftKey && (document.activeElement === first || !mobileDrawerRef.current?.contains(document.activeElement))) {
            event.preventDefault(); last.focus()
          } else if (!event.shiftKey && (document.activeElement === last || !mobileDrawerRef.current?.contains(document.activeElement))) {
            event.preventDefault(); first.focus()
          }
        }
      }
      document.addEventListener('keydown', onKeyDown)
      return () => { document.removeEventListener('keydown', onKeyDown); document.body.style.overflow = previousOverflow }
    } else if (wasMobileOpenRef.current) {
      wasMobileOpenRef.current = false
      mobileTriggerRef.current?.focus()
    }
  }, [mobileOpen])

  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 861px)')
    const closeDrawer = () => { setMoreOpen(false); if (desktop.matches) setMobileOpen(false) }
    desktop.addEventListener('change', closeDrawer)
    return () => desktop.removeEventListener('change', closeDrawer)
  }, [])

  useEffect(() => {
    if (!resizing) return
    const move = (event: PointerEvent) => setWidth(Math.min(MAX_WIDTH, Math.max(MIN_WIDTH, Math.round(event.clientX))))
    const finish = () => setResizing(false)
    document.addEventListener('pointermove', move)
    document.addEventListener('pointerup', finish)
    document.addEventListener('pointercancel', finish)
    window.addEventListener('blur', finish)
    return () => {
      document.removeEventListener('pointermove', move)
      document.removeEventListener('pointerup', finish)
      document.removeEventListener('pointercancel', finish)
      window.removeEventListener('blur', finish)
    }
  }, [resizing])

  const startResize = useCallback(
    (event: React.PointerEvent<HTMLDivElement>) => {
      if (collapsed) return
      event.preventDefault()
      setResizing(true)

    },
    [collapsed]
  )

  const handleResizeKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if (collapsed) return
    if (event.key === 'ArrowLeft') {
      event.preventDefault()
      setWidth((w) => Math.max(MIN_WIDTH, w - 12))
    } else if (event.key === 'ArrowRight') {
      event.preventDefault()
      setWidth((w) => Math.min(MAX_WIDTH, w + 12))
    } else if (event.key === 'Home' || event.key === 'End') {
      event.preventDefault()
      setWidth(event.key === 'Home' ? MIN_WIDTH : MAX_WIDTH)
    }
  }

  const handleNavSelect = (id: string) => {
    setMoreOpen(false)
    setMobileOpen(false)
    onNavigate(id)
  }

  const isTabActive = (id: string) => {
    if (id === 'home') return currentTab === 'home' || currentTab === 'dashboard'
    if (id === 'clips') return currentTab === 'clips' || currentTab === 'projects'
    return currentTab === id
  }

  const renderNavGroups = (isRailCollapsed: boolean) => (
    <nav className="studio-sidebar-nav" aria-label="Workspace navigation">
      {NAV_GROUPS.filter(group=>!isRailCollapsed || group.items.some(item=>CORE_NAV.has(item.id))).map((group) => (
        <div key={group.label} className="studio-nav-group" role="group" aria-label={group.label}>
          <span className="studio-nav-group-label">{group.label}</span>
          {group.items.filter(item=>!isRailCollapsed || CORE_NAV.has(item.id)).map((item) => {
            const active = isTabActive(item.id)
            const badge = item.id === 'clips' && projectCount > 0 ? projectCount : undefined
            return (
              <button
                key={item.id}
                type="button"
                className={`studio-nav-item ${active ? 'is-active' : ''}`}
                aria-current={active ? 'page' : undefined}
                aria-label={isRailCollapsed ? item.label : undefined}
                title={isRailCollapsed ? item.label : undefined}
                onClick={() => handleNavSelect(item.id)}
              >
                <span className="studio-nav-icon">{item.icon}</span>
                {!isRailCollapsed && <span className="studio-nav-label">{item.label}</span>}
                {!isRailCollapsed && badge !== undefined && <span className="studio-nav-badge">{badge}</span>}
              </button>
            )
          })}
        </div>
      ))}
    </nav>
  )

  const currentLabel = TAB_LABELS[currentTab] || 'Dashboard'

  return (
    <div className="studio-shell-layout media-gallery-theme creative-studio-theme">
      {/* DESKTOP RETRACTABLE RAIL */}
      <aside
        className={`studio-sidebar ${collapsed ? 'is-collapsed' : ''} ${resizing ? 'is-resizing' : ''}`}
        style={{ width: collapsed ? 72 : width }}
        aria-label="Primary sidebar"
        inert={mobileOpen}
      >
        <div className="studio-sidebar-header">
          {!collapsed && (
            <button
              type="button"
              className="studio-brand-btn"
              onClick={() => handleNavSelect('home')}
              title="IdeoGen Dashboard"
            >
              <span className="studio-brand-mark" aria-hidden="true">✦</span>
              <span className="studio-brand-text">
                IDEOGEN<span className="studio-brand-dot">.</span>
              </span>
            </button>
          )}
          <button
            type="button"
            className="studio-rail-toggle"
            onClick={() => setCollapsed((prev) => !prev)}
            aria-expanded={!collapsed}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <rect x="3" y="3" width="18" height="18" rx="2" />
              <line x1="9" y1="3" x2="9" y2="21" />
            </svg>
          </button>
        </div>

        <div className="studio-sidebar-cta-wrap">
          <button
            type="button"
            className="studio-new-project-btn"
            onClick={() => {
              setMobileOpen(false)
              onNewVideo()
            }}
            aria-label={collapsed ? 'New project' : undefined}
            title="Start a new video clip or edit"
          >
            <span aria-hidden="true">＋</span>
            {!collapsed && <span>New project</span>}
          </button>
        </div>

        {renderNavGroups(collapsed)}
        {collapsed && <div className="studio-more-wrap" ref={moreRef}>
          <button ref={moreTriggerRef} type="button" className="studio-nav-item studio-more-trigger" aria-label="More tools" aria-expanded={moreOpen} onClick={()=>setMoreOpen(value=>!value)} title="More tools"><span aria-hidden="true">•••</span></button>
          {moreOpen && <div className="studio-more-panel" role="region" aria-label="More studio tools"><span>More from your studio</span>{NAV_GROUPS.flatMap(group=>group.items).filter(item=>!CORE_NAV.has(item.id)).map(item=><button key={item.id} type="button" aria-current={isTabActive(item.id)?'page':undefined} onClick={()=>handleNavSelect(item.id)}><span>{item.icon}</span>{item.label}</button>)}</div>}
        </div>}

        <div className="studio-sidebar-footer">
          <div className="studio-workspace-badge" title="Your workspace">
            <span className="studio-avatar-circle" aria-hidden="true">✦</span>
            {!collapsed && (
              <div className="studio-workspace-meta">
                <strong>Your workspace</strong>
                <span>Video studio</span>
              </div>
            )}
          </div>
          {!collapsed && (
            <button
              type="button"
              className="studio-rail-toggle"
              onClick={() => handleNavSelect('integrations')}
              aria-label="Workspace settings and integrations"
              title="Settings & Integrations"
            >
              ⚙
            </button>
          )}
        </div>

        {!collapsed && (
          <div
            className="studio-sidebar-resizer"
            role="separator"
            aria-orientation="vertical"
            aria-label="Resize sidebar"
            aria-valuemin={MIN_WIDTH}
            aria-valuemax={MAX_WIDTH}
            aria-valuenow={width}
            tabIndex={0}
            onPointerDown={startResize}
            onKeyDown={handleResizeKeyDown}
          />
        )}
      </aside>

      {/* MOBILE OVERLAY SIDEBAR */}
      {mobileOpen && (
        <div
          className="studio-mobile-backdrop"
          onClick={() => setMobileOpen(false)}
          role="presentation"
        >
          <aside
            ref={mobileDrawerRef}
            className="studio-mobile-drawer"
            role="dialog"
            aria-modal="true"
            aria-label="Mobile navigation drawer"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="studio-sidebar-header">
              <button
                type="button"
                className="studio-brand-btn"
                onClick={() => handleNavSelect('home')}
              >
                <span className="studio-brand-mark" aria-hidden="true">✦</span>
                <span className="studio-brand-text">
                  IDEOGEN<span className="studio-brand-dot">.</span>
                </span>
              </button>
              <button
                ref={mobileCloseBtnRef}
                type="button"
                className="studio-rail-toggle"
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation menu"
              >
                ✕
              </button>
            </div>
            <div className="studio-sidebar-cta-wrap">
              <button
                type="button"
                className="studio-new-project-btn"
                onClick={() => {
                  setMobileOpen(false)
                  onNewVideo()
                }}
              >
                <span aria-hidden="true">＋</span>
                <span>New project</span>
              </button>
            </div>
            {renderNavGroups(false)}
          </aside>
        </div>
      )}

      {/* MAIN VIEWPORT COLUMN */}
      <div className="studio-shell-main-col" inert={mobileOpen}>
        <header className="studio-slim-header">
          <div className="studio-slim-header-left">
            <button
              ref={mobileTriggerRef}
              type="button"
              className="studio-mobile-menu-btn"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              aria-expanded={mobileOpen}
            >
              ☰
            </button>
            <div className="studio-header-breadcrumb" aria-label="Breadcrumb">
              <span className="studio-breadcrumb-root">Studio</span>
              <span className="studio-breadcrumb-sep" aria-hidden="true">/</span>
              <span className="studio-breadcrumb-current">{currentLabel}</span>
            </div>
          </div>

          <nav className="studio-mode-switch" aria-label="Studio mode">
            <button type="button" aria-pressed={currentTab==='home' || currentTab==='dashboard'} onClick={()=>handleNavSelect('home')}>Create</button>
            <button type="button" aria-pressed={currentTab==='templates'} onClick={()=>handleNavSelect('templates')}>Explore</button>
          </nav>

          <div className="studio-slim-header-right">
            {running && (
              <span className="studio-header-status-pill" role="status">
                <span aria-hidden="true">◌</span>
                <span>Pipeline active</span>
              </span>
            )}
            {onRefreshJobs && (
              <button
                type="button"
                className="studio-header-btn"
                onClick={onRefreshJobs}
                disabled={jobsLoading}
                aria-label="Refresh projects"
                title="Refresh project list"
              >
                <span aria-hidden="true">↻</span>
              </button>
            )}
            {currentTab !== 'home' && currentTab !== 'dashboard' && <>{currentTab !== 'templates' && <button
              type="button"
              className="studio-header-btn studio-header-template-link"
              onClick={() => handleNavSelect('templates')}
            >
              Templates
            </button>}
            <button
              type="button"
              className="studio-header-btn is-primary"
              onClick={onNewVideo}
            >
              <span aria-hidden="true">+</span>
              <span>New video</span>
            </button></>}
          </div>
        </header>

        {children}
      </div>
    </div>
  )
}

export default StudioSidebarLayout
