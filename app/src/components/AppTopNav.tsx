import { designCopy, redesignedUI } from '../design-system/redesign'
import React, { useState, useRef, useEffect } from 'react'

export interface AppTopNavProps {
  currentTab: 'home' | 'clips' | 'templates' | string
  projectCount?: number
  onNavigate: (tab: 'home' | 'clips' | 'templates' | string) => void
  onNewVideo?: () => void
}

export const AppTopNav: React.FC<AppTopNavProps> = ({
  currentTab,
  projectCount = 0,
  onNavigate,
  onNewVideo
}) => {
  const [toolsOpen, setToolsOpen] = useState(false)
  const [accountOpen, setAccountOpen] = useState(false)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  const toolsRef = useRef<HTMLDivElement>(null)
  const accountRef = useRef<HTMLDivElement>(null)

  // Close dropdowns on outside click
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (toolsRef.current && !toolsRef.current.contains(e.target as Node)) {
        setToolsOpen(false)
      }
      if (accountRef.current && !accountRef.current.contains(e.target as Node)) {
        setAccountOpen(false)
      }
    }
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return
      setToolsOpen(false)
      setAccountOpen(false)
      setMobileMenuOpen(false)
    }
    document.addEventListener('mousedown', handleClickOutside)
    document.addEventListener('keydown', closeOnEscape)
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', closeOnEscape)
    }
  }, [])

  const handleToolClick = (toolKey: string) => {
    setToolsOpen(false)
    setMobileMenuOpen(false)
    onNavigate(toolKey)
  }

  const handleNavClick = (tab: 'home' | 'clips' | 'templates' | 'analytics') => {
    setMobileMenuOpen(false)
    onNavigate(tab)
  }

  return (
    <header className="app-top-nav">
      {/* 1. LEFT: IDEOGEN Brand Wordmark */}
      <div className="nav-left-brand">
        <button
          type="button"
          className="nav-brand-wrap"
          aria-current={currentTab === 'home' ? 'page' : undefined}
          onClick={() => handleNavClick('home')}
          title="IDEOGEN Home"
        >
          <span className="nav-brand-logo">
            <span className="nav-brand-icon">✦</span>
            <span>
              IDEOGEN<span className="brand-dot">.</span>
            </span>
          </span>
        </button>
      </div>

      {/* 2. CENTER: Rounded Pill Navigation Group */}
      <nav className="nav-center-group" aria-label="Main Navigation">
        <button
          type="button"
          className={`nav-tab-pill ${currentTab === 'home' ? 'active' : ''}`}
          aria-current={currentTab === 'home' ? 'page' : undefined}
          onClick={() => handleNavClick('home')}
        >
          Home
        </button>

        <button
          type="button"
          className={`nav-tab-pill ${currentTab === 'clips' || currentTab === 'projects' ? 'active' : ''}`}
          aria-current={currentTab === 'clips' ? 'page' : undefined}
          onClick={() => handleNavClick('clips')}
        >
          <span>Projects</span>
          {projectCount > 0 && <span className="nav-count-badge">{projectCount}</span>}
        </button>

        <button
          type="button"
          className={`nav-tab-pill ${currentTab === 'templates' ? 'active' : ''}`}
          aria-current={currentTab === 'templates' ? 'page' : undefined}
          onClick={() => handleNavClick('templates')}
        >
          Templates
        </button>
        {redesignedUI && <button type="button" className={`nav-tab-pill ${currentTab === 'analytics' ? 'active' : ''}`}
          aria-current={currentTab === 'analytics' ? 'page' : undefined} onClick={() => handleNavClick('analytics')}>{designCopy.performance}</button>}
      </nav>

      {/* 3. RIGHT: Actions (Tools menu, + New video, Account menu) */}
      <div className="nav-right-actions">
        {/* Tools Menu Dropdown */}
        <div className="tools-dropdown-container" ref={toolsRef}>
          <button
            type="button"
            className={`btn-tools-trigger ${toolsOpen ? 'active' : ''}`}
            onClick={() => setToolsOpen(!toolsOpen)}
            aria-expanded={toolsOpen}
            aria-label={redesignedUI ? designCopy.advanced : 'Secondary tools'}
          >
            <span>{redesignedUI ? designCopy.advanced : 'Tools'}</span>
            <span className="dropdown-arrow">{toolsOpen ? '▴' : '▾'}</span>
          </button>

          {toolsOpen && (
            <div className="tools-dropdown-menu" role="menu">
              <button
                type="button"
                className="tools-menu-item"
                onClick={() => handleToolClick('video_intelligence')}
                role="menuitem"
              >
                <span className="tool-icon" aria-hidden="true">VI</span>
                <span>{redesignedUI ? designCopy.sourceLibrary : 'Video Intelligence'}</span>
              </button>

              <button
                type="button"
                className="tools-menu-item"
                onClick={() => handleToolClick('analytics')}
                role="menuitem"
              >
                <span className="tool-icon" aria-hidden="true">AN</span>
                <span>{redesignedUI ? designCopy.performance : 'Analytics'}</span>
              </button>

              <button
                type="button"
                className="tools-menu-item"
                onClick={() => handleToolClick('campaigns')}
                role="menuitem"
              >
                <span className="tool-icon" aria-hidden="true">CA</span>
                <span>Campaigns</span>
              </button>

              <button type="button" className="tools-menu-item" onClick={() => handleToolClick('calendar')} role="menuitem">
                <span className="tool-icon" aria-hidden="true">CAL</span>
                <span>Calendar</span>
              </button>

              <div className="tools-menu-divider" />

              <button
                type="button"
                className="tools-menu-item"
                onClick={() => handleToolClick('system_lab')}
                role="menuitem"
              >
                <span className="tool-icon" aria-hidden="true">LAB</span>
                <span>System Lab</span>
              </button>

              <button
                type="button"
                className="tools-menu-item"
                onClick={() => handleToolClick('pages')}
                role="menuitem"
              >
                <span className="tool-icon" aria-hidden="true">PT</span>
                <span>Page Tree</span>
              </button>

              <div className="tools-menu-divider" />

              <button
                type="button"
                className="tools-menu-item"
                onClick={() => handleToolClick('integrations')}
                role="menuitem"
              >
                <span className="tool-icon" aria-hidden="true">SET</span>
                <span>Settings & Integrations</span>
              </button>
            </div>
          )}
        </div>

        {/* + New video Button (White Pill with Black Text) */}
        <button
          type="button"
          className="btn-nav-new-video"
          onClick={onNewVideo || (() => handleNavClick('home'))}
          title="Create a new video clip or edit"
        >
          <span className="plus-symbol" aria-hidden="true">+</span>
          <span>New video</span>
        </button>

        {/* Account Menu */}
        <div className="account-dropdown-container" ref={accountRef}>
          <button
            type="button"
            className="btn-account-avatar"
            onClick={() => setAccountOpen(!accountOpen)}
            aria-expanded={accountOpen}
            aria-label="Account menu"
          >
            M
          </button>

          {accountOpen && (
            <div className="tools-dropdown-menu account-menu" role="menu">
              <div className="account-menu-header">
                <strong className="user-name-title">Mike</strong>
                <span className="user-plan-sub">Personal Workspace</span>
              </div>
              <div className="tools-menu-divider" />
              <button
                type="button"
                className="tools-menu-item"
                onClick={() => {
                  setAccountOpen(false)
                  onNavigate('integrations')
                }}
              >
                <span>⚙</span>
                <span>Workspace Settings</span>
              </button>
              <button
                type="button"
                className="tools-menu-item"
                onClick={() => {
                  setAccountOpen(false)
                  onNavigate('system_lab')
                }}
              >
                <span>🧪</span>
                <span>Developer Mode</span>
              </button>
            </div>
          )}
        </div>

        {/* Mobile Hamburger Toggle */}
        <button
          type="button"
          className="btn-mobile-nav-toggle"
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          aria-label="Toggle navigation menu"
        >
          {mobileMenuOpen ? '✕' : '☰'}
        </button>
      </div>

      {/* Mobile Slide-down Drawer */}
      {mobileMenuOpen && (
        <div className="mobile-nav-drawer" role="navigation" aria-label="Mobile navigation">
          <div className="mobile-nav-links">
            <button
              type="button"
              className={`mobile-nav-item ${currentTab === 'home' ? 'active' : ''}`}
              aria-current={currentTab === 'home' ? 'page' : undefined}
          onClick={() => handleNavClick('home')}
            >
              <span>🏠</span>
              <span>Home</span>
            </button>
            <button
              type="button"
              className={`mobile-nav-item ${currentTab === 'clips' ? 'active' : ''}`}
              aria-current={currentTab === 'clips' ? 'page' : undefined}
          onClick={() => handleNavClick('clips')}
            >
              <span>📁</span>
              <span>Projects ({projectCount})</span>
            </button>
            <button
              type="button"
              className={`mobile-nav-item ${currentTab === 'templates' ? 'active' : ''}`}
              aria-current={currentTab === 'templates' ? 'page' : undefined}
          onClick={() => handleNavClick('templates')}
            >
              <span>✦</span>
              <span>Templates</span>
            </button>

            <div className="mobile-nav-divider" />
            <div className="mobile-nav-section-title">{redesignedUI ? designCopy.advanced : 'Tools & Labs'}</div>

            <button
              type="button"
              className="mobile-nav-item"
              onClick={() => handleToolClick('video_intelligence')}
            >
              <span>🧠</span>
              <span>{redesignedUI ? designCopy.sourceLibrary : 'Video Intelligence'}</span>
            </button>
            <button
              type="button"
              className="mobile-nav-item"
              onClick={() => handleToolClick('analytics')}
            >
              <span>📊</span>
              <span>{redesignedUI ? designCopy.performance : 'Analytics'}</span>
            </button>
            <button
              type="button"
              className="mobile-nav-item"
              onClick={() => handleToolClick('campaigns')}
            >
              <span>CA</span>
              <span>Campaigns</span>
            </button>
            <button type="button" className="mobile-nav-item" onClick={() => handleToolClick('calendar')}>
              <span>CAL</span>
              <span>Calendar</span>
            </button>
            <button
              type="button"
              className="mobile-nav-item"
              onClick={() => handleToolClick('system_lab')}
            >
              <span>🧪</span>
              <span>System Lab</span>
            </button>
            <button
              type="button"
              className="mobile-nav-item"
              onClick={() => handleToolClick('pages')}
            >
              <span>🌲</span>
              <span>Page Tree</span>
            </button>
            <button
              type="button"
              className="mobile-nav-item"
              onClick={() => handleToolClick('integrations')}
            >
              <span>⚙</span>
              <span>Settings</span>
            </button>
          </div>
        </div>
      )}
    </header>
  )
}

export default AppTopNav
