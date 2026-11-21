import { useEffect, useState } from 'react'
import { api } from '../api'
import type { GoldClipsResponse } from '../types'
import './GoldRetentionModal.css'

interface Props {
  onClose: () => void
}

export default function GoldRetentionModal({ onClose }: Props) {
  const [data, setData] = useState<GoldClipsResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [activeTab, setActiveTab] = useState<'dylan' | 'datasets' | 'rules'>('dylan')

  useEffect(() => {
    let active = true
    api.getGoldClips()
      .then(res => {
        if (active) {
          setData(res)
          setLoading(false)
        }
      })
      .catch(() => {
        if (active) setLoading(false)
      })
    return () => { active = false }
  }, [])

  return (
    <div className="grm-overlay" onClick={onClose} role="dialog" aria-modal="true" aria-label="Gold References & Retention DNA">
      <div className="grm-modal" onClick={e => e.stopPropagation()}>
        <header className="grm-header">
          <div className="grm-header-title">
            <span className="grm-rainbow-pill">✦ GOLD DNA</span>
            <h2>Reference Clips & Retention Blueprint</h2>
          </div>
          <button type="button" className="grm-close" onClick={onClose} aria-label="Close dialog">✕</button>
        </header>

        <nav className="grm-tabs">
          <button
            type="button"
            className={activeTab === 'dylan' ? 'active' : ''}
            onClick={() => setActiveTab('dylan')}
          >
            Dylan Page 1:1 DNA ({data?.dylan_references.length ?? 3})
          </button>
          <button
            type="button"
            className={activeTab === 'datasets' ? 'active' : ''}
            onClick={() => setActiveTab('datasets')}
          >
            Gold Benchmarks (Anton, Boxer, Lacy)
          </button>
          <button
            type="button"
            className={activeTab === 'rules' ? 'active' : ''}
            onClick={() => setActiveTab('rules')}
          >
            Actionable Retention Rules
          </button>
        </nav>

        <div className="grm-body">
          {loading ? (
            <div className="grm-loading">Loading gold reference clips & editor DNA...</div>
          ) : (
            <>
              {activeTab === 'dylan' && (
                <div className="grm-dylan-section">
                  <p className="grm-desc">
                    Analyzed directly from <code>dylanpage.ning</code> Instagram Reels. These standards define the <strong>Dylan DNA</strong> template: 0.20s curtain animation into 60/40 split B-roll, 100% cover display, seam-aligned hook card auto-deleting after 3.2s, and shadow-only uppercase typography.
                  </p>

                  <div className="grm-grid">
                    {data?.dylan_references.map(ref => (
                      <article key={ref.id} className="grm-card">
                        <div className="grm-video-container">
                          <video
                            src={ref.video_url}
                            controls
                            poster={ref.preview_img}
                            preload="metadata"
                            playsInline
                          />
                        </div>
                        <div className="grm-card-content">
                          <h3>{ref.title}</h3>
                          <p className="grm-card-features">{ref.features}</p>
                          <a
                            href={ref.source_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="grm-ref-link"
                          >
                            View original on Instagram ↗
                          </a>
                        </div>
                      </article>
                    ))}
                  </div>
                </div>
              )}

              {activeTab === 'datasets' && (
                <div className="grm-datasets-section">
                  <p className="grm-desc">
                    Verified human editor cuts from <strong>Anton</strong>, <strong>Boxer</strong>, and <strong>Lacy</strong>. Across all datasets, 100% of gold human edits feature verified internal omissions (non-contiguous source passages) rather than raw continuous cuts.
                  </p>

                  <div className="grm-dataset-list">
                    {data?.datasets.map(ds => (
                      <div key={ds.dataset} className="grm-dataset-card">
                        <div className="grm-dataset-header">
                          <h3>{ds.dataset}</h3>
                          <span className="grm-badge">{ds.clips.length} Gold Clips</span>
                        </div>
                        <div className="grm-clip-pills">
                          {ds.clips.map(c => (
                            <div key={c.clip_id} className="grm-clip-item">
                              <div className="grm-clip-item-top">
                                <strong>{c.clip_id}</strong>
                                <span>{c.duration_s.toFixed(1)}s</span>
                              </div>
                              <small>
                                {c.retention_passages?.length || 0} retained passages · {c.origin}
                              </small>
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {activeTab === 'rules' && (
                <div className="grm-rules-section">
                  <p className="grm-desc">
                    Editorial blueprint enforced during auto-clipping and Dylan DNA rendering:
                  </p>

                  <div className="grm-rules-grid">
                    {data?.retention_rules.map((rule, idx) => (
                      <div key={idx} className="grm-rule-card">
                        <span className="grm-rule-idx">0{idx + 1}</span>
                        <div>
                          <h4>{rule.title}</h4>
                          <p>{rule.description}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>

        <footer className="grm-footer">
          <span>Editor DNA v2.1 Verified</span>
          <button type="button" className="grm-done-btn" onClick={onClose}>Done</button>
        </footer>
      </div>
    </div>
  )
}
