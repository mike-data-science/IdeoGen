import { redesignedUI } from '../design-system/redesign'
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api } from '../api'
import type { LoopClip, LoopLinked, LoopOverview, LoopPlatform, LoopUnlinked } from '../types'
import IgModal from './IgModal'

/**
 * Multi-platform Feedback Loop — predicted score vs what Instagram Reels,
 * YouTube Shorts, and TikTok actually did.
 */

interface Props {
  initialPlatform?: LoopPlatform
  onOverviewChange?: (overviews: Partial<Record<LoopPlatform, LoopOverview>>) => void
}

const PLATFORM_META: Record<
  LoopPlatform,
  {
    label: string
    shortLabel: string
    mediaNoun: string
    mediaNounUpper: string
    scoreLabel: string
    connectLabel: string
    placeholder: string
    hint: string
    icon: ReactNode
  }
> = {
  instagram: {
    label: 'Instagram Reels',
    shortLabel: 'Instagram',
    mediaNoun: 'Reels',
    mediaNounUpper: 'REELS',
    scoreLabel: 'reels',
    connectLabel: 'CONNECT INSTAGRAM',
    placeholder: 'Meta App OAuth',
    hint: 'Connect your Instagram professional account via your Meta App.',
    icon: (
      <svg viewBox="0 0 24 24" width="15" height="15" stroke="currentColor" strokeWidth="2" fill="none" strokeLinecap="round" strokeLinejoin="round">
        <rect x="2" y="2" width="20" height="20" rx="5" ry="5" />
        <path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z" />
        <line x1="17.5" y1="6.5" x2="17.51" y2="6.5" />
      </svg>
    )
  },
  youtube: {
    label: 'YouTube Shorts',
    shortLabel: 'YouTube',
    mediaNoun: 'Shorts',
    mediaNounUpper: 'SHORTS',
    scoreLabel: 'shorts',
    connectLabel: 'CONNECT YOUTUBE',
    placeholder: '@yourchannel or https://youtube.com/@yourchannel',
    hint: 'Enter your YouTube channel @handle or channel URL to sync your Shorts views, likes, and thumbnails.',
    icon: (
      <svg viewBox="0 0 24 24" width="15" height="15" stroke="currentColor" strokeWidth="2" fill="none" strokeLinecap="round" strokeLinejoin="round">
        <path d="M22.54 6.42a2.78 2.78 0 0 0-1.94-2C18.88 4 12 4 12 4s-6.88 0-8.6.46a2.78 2.78 0 0 0-1.94 2A29 29 0 0 0 1 11.75a29 29 0 0 0 .46 5.33A2.78 2.78 0 0 0 3.4 19c1.72.46 8.6.46 8.6.46s6.88 0 8.6-.46a2.78 2.78 0 0 0 1.94-2 29 29 0 0 0 .46-5.25 29 29 0 0 0-.46-5.33z" />
        <polygon points="9.75 15.02 15.5 11.75 9.75 8.48 9.75 15.02" />
      </svg>
    )
  },
  tiktok: {
    label: 'TikTok',
    shortLabel: 'TikTok',
    mediaNoun: 'TikToks',
    mediaNounUpper: 'TIKTOKS',
    scoreLabel: 'tiktok',
    connectLabel: 'CONNECT TIKTOK',
    placeholder: '@yourhandle or https://tiktok.com/@yourhandle',
    hint: 'Enter your TikTok @handle or profile URL to sync your posted TikTok videos, views, and likes.',
    icon: (
      <svg viewBox="0 0 24 24" width="15" height="15" stroke="currentColor" strokeWidth="2" fill="none" strokeLinecap="round" strokeLinejoin="round">
        <path d="M9 12a4 4 0 1 0 4 4V4a5 5 0 0 0 5 5" />
      </svg>
    )
  }
}

const SUB_ABBR: [string, string][] = [
  ['hook', 'HK'],
  ['funniness', 'FN'],
  ['shock', 'SH'],
  ['curiosity_gap', 'CG'],
  ['value', 'VL']
]

function fmtViews(v: number | null | undefined): string {
  if (v == null) return '—'
  if (v >= 1_000_000) return `${(v / 1_000_000).toFixed(1)}M`
  if (v >= 10_000) return `${Math.round(v / 1000)}k`
  if (v >= 1_000) return `${(v / 1000).toFixed(1)}k`
  return String(v)
}

function fmtAgo(epoch: number | null | undefined): string {
  if (!epoch) return 'never'
  const mins = Math.max(0, (Date.now() / 1000 - epoch) / 60)
  if (mins < 1) return 'just now'
  if (mins < 60) return `${Math.round(mins)}m ago`
  if (mins < 48 * 60) return `${Math.round(mins / 60)}h ago`
  return `${Math.round(mins / 1440)}d ago`
}

function fmtDate(epoch: number | null | undefined): string {
  if (!epoch) return '?'
  return new Date(epoch * 1000).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
}

function detailLabel(row: LoopLinked, platform: LoopPlatform): string {
  if (platform === 'instagram') {
    const ms = row.metrics?.ig_reels_avg_watch_time
    let watch = '— watch'
    if (ms != null) {
      const secs = ms / 1000
      watch = row.clip_duration
        ? `${secs.toFixed(1)}s (${Math.round((secs / row.clip_duration) * 100)}%)`
        : `${secs.toFixed(1)}s`
    }
    const skip =
      row.metrics?.reels_skip_rate != null
        ? `${Number(row.metrics.reels_skip_rate).toFixed(0)}% skip`
        : '— skip'
    return `${watch} · ${skip}`
  }
  const likes = row.metrics?.likes != null ? `${fmtViews(row.metrics.likes)} likes` : '— likes'
  const comments = row.metrics?.comments != null ? `${fmtViews(row.metrics.comments)} comments` : '— comments'
  return `${likes} · ${comments}`
}

function Sparkline({ points }: { points: { age_hours: number | null; views: number | null }[] }) {
  const usable = points.filter((p) => p.age_hours != null && p.views != null)
  if (usable.length < 2) return <span className="loop-spark-empty mono">·</span>
  const xs = usable.map((p) => p.age_hours as number)
  const ys = usable.map((p) => p.views as number)
  const xMin = Math.min(...xs)
  const xMax = Math.max(...xs)
  const yMax = Math.max(...ys, 1)
  const path = usable
    .map((p, i) => {
      const x = xMax > xMin ? ((p.age_hours! - xMin) / (xMax - xMin)) * 56 + 2 : 30
      const y = 16 - ((p.views! / yMax) * 13 + 1)
      return `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`
    })
    .join(' ')
  return (
    <svg className="loop-spark" width="60" height="18" viewBox="0 0 60 18">
      <path d={path} fill="none" stroke="var(--amber)" strokeWidth="1.5" />
    </svg>
  )
}

function Scatter({ rows, scoreLabel }: { rows: LoopLinked[]; scoreLabel: string }) {
  const points = rows.filter((r) => r.metrics?.views != null && !r.media_deleted)
  if (points.length < 2) return null
  const W = 660
  const H = 300
  const PAD = { l: 52, r: 16, t: 14, b: 34 }
  const views = points.map((p) => Math.max(1, p.metrics!.views!))
  const yLo = Math.floor(Math.log10(Math.min(...views)))
  const yHi = Math.ceil(Math.log10(Math.max(...views) * 1.2))
  const yTicks: number[] = []
  for (let e = yLo; e <= yHi; e++) yTicks.push(e)
  const x = (score: number) => PAD.l + (score / 100) * (W - PAD.l - PAD.r)
  const y = (v: number) =>
    H - PAD.b - ((Math.log10(Math.max(1, v)) - yLo) / Math.max(0.001, yHi - yLo)) * (H - PAD.t - PAD.b)
  return (
    <svg
      className="loop-scatter-svg"
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`predicted ${scoreLabel} score versus actual views`}
    >
      {[0, 25, 50, 75, 100].map((s) => (
        <g key={s}>
          <line x1={x(s)} y1={PAD.t} x2={x(s)} y2={H - PAD.b} stroke="var(--line)" strokeWidth="1" />
          <text x={x(s)} y={H - 14} textAnchor="middle" className="loop-axis">
            {s}
          </text>
        </g>
      ))}
      {yTicks.map((e) => (
        <g key={e}>
          <line x1={PAD.l} y1={y(10 ** e)} x2={W - PAD.r} y2={y(10 ** e)} stroke="var(--line)" strokeWidth="1" />
          <text x={PAD.l - 8} y={y(10 ** e) + 4} textAnchor="end" className="loop-axis">
            {fmtViews(10 ** e)}
          </text>
        </g>
      ))}
      <text x={(W + PAD.l - PAD.r) / 2} y={H - 2} textAnchor="middle" className="loop-axis-label">
        predicted {scoreLabel} score
      </text>
      {points.map((p) => {
        const thumb = p.ig_thumb ?? p.clip_thumb
        const cx = x(p.reels_score)
        const cy = y(p.metrics!.views!)
        return (
          <g key={p.media_id}>
            <title>{`${p.summary || p.media_id} — score ${p.reels_score}, ${fmtViews(p.metrics!.views)} views`}</title>
            {thumb ? (
              <image
                href={api.fileUrl(thumb)}
                x={cx - 10}
                y={cy - 17}
                width="20"
                height="34"
                preserveAspectRatio="xMidYMid slice"
                clipPath="inset(0 round 3px)"
              />
            ) : (
              <circle cx={cx} cy={cy} r="5" fill="var(--amber)" />
            )}
          </g>
        )
      })}
    </svg>
  )
}

export default function SocialLoopPanel({ initialPlatform = 'instagram', onOverviewChange }: Props) {
  const [platform, setPlatform] = useState<LoopPlatform>(initialPlatform)
  const [overviews, setOverviews] = useState<Partial<Record<LoopPlatform, LoopOverview>>>({})
  const [loadError, setLoadError] = useState<string | null>(null)
  const [syncing, setSyncing] = useState(false)
  const [syncNote, setSyncNote] = useState<string | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [showConnect, setShowConnect] = useState(false)
  const [channelInput, setChannelInput] = useState('')
  const [connectBusy, setConnectBusy] = useState(false)
  const [connectMsg, setConnectMsg] = useState<string | null>(null)
  const [showChangelog, setShowChangelog] = useState(false)
  const [pickerFor, setPickerFor] = useState<LoopUnlinked | null>(null)

  const overview = overviews[platform] ?? null
  const meta = PLATFORM_META[platform]

  const refresh = useCallback(
    async (targetPlatform: LoopPlatform = platform) => {
      try {
        const data = await api.loopOverview(targetPlatform)
        setOverviews((prev) => {
          const next = { ...prev, [targetPlatform]: data }
          onOverviewChange?.(next)
          return next
        })
        setLoadError(null)
      } catch (err) {
        setLoadError(String(err))
      }
    },
    [platform, onOverviewChange]
  )

  // Also load the other platforms quietly on mount so the tab badges & summary metrics are populated
  useEffect(() => {
    ;(['instagram', 'youtube', 'tiktok'] as LoopPlatform[]).forEach((p) => {
      api
        .loopOverview(p)
        .then((data) => {
          setOverviews((prev) => {
            const next = { ...prev, [p]: data }
            onOverviewChange?.(next)
            return next
          })
        })
        .catch(() => null)
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    setSyncNote(null)
    void refresh(platform)
  }, [platform, refresh])

  const doSync = useCallback(async () => {
    setSyncing(true)
    setSyncNote(null)
    try {
      const summary = await api.loopSync(platform)
      if (!summary.ok) {
        setSyncNote(summary.error === 'not_connected' ? null : `sync failed: ${summary.error}`)
      } else {
        const bits = [
          summary.new_media ? `${summary.new_media} new` : null,
          summary.snapshots_pulled ? `${summary.snapshots_pulled} snapshots` : null,
          summary.fit?.applied ? `calibration v${summary.fit.version} applied` : null
        ].filter(Boolean)
        setSyncNote(bits.length ? bits.join(' · ') : 'up to date')
      }
    } catch (err) {
      setSyncNote(`sync failed: ${err}`)
    } finally {
      setSyncing(false)
      void refresh(platform)
    }
  }, [platform, refresh])

  // Opportunistic sync when entering a stale connected platform tab
  useEffect(() => {
    if (!overview?.connected) return
    const stale = !overview.last_synced_at || Date.now() / 1000 - overview.last_synced_at > 3600
    if (stale && !syncing) void doSync()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [platform, overview?.connected])

  const handleConnectSocial = async () => {
    if (!channelInput.trim() || platform === 'instagram') return
    setConnectBusy(true)
    setConnectMsg('Checking channel & syncing initial videos…')
    try {
      const res = await api.loopConnect(platform, channelInput.trim())
      setConnectMsg(res.username ? `Connected as @${res.username}` : 'Connected!')
      setChannelInput('')
      await refresh(platform)
      setShowConnect(false)
      void doSync()
    } catch (err: any) {
      setConnectMsg(err?.message || String(err))
    } finally {
      setConnectBusy(false)
    }
  }

  const handleDisconnect = async () => {
    if (!confirm(`Disconnect ${meta.label} account?`)) return
    await api.loopDisconnect(platform)
    await refresh(platform)
  }

  const link = useCallback(
    async (jobId: string, clip: number, mediaId: string, source: 'manual' | 'match_confirmed') => {
      setBusy(mediaId)
      try {
        await api.igLink(jobId, clip, mediaId, source, platform)
        setPickerFor(null)
        await refresh(platform)
      } finally {
        setBusy(null)
      }
    },
    [platform, refresh]
  )

  const reject = useCallback(
    async (mediaId: string, jobId: string, clip: number) => {
      setBusy(mediaId)
      try {
        await api.igReject(mediaId, jobId, clip)
        await refresh(platform)
      } finally {
        setBusy(null)
      }
    },
    [platform, refresh]
  )

  const unlink = useCallback(
    async (mediaId: string) => {
      setBusy(mediaId)
      try {
        await api.igUnlink(mediaId)
        await refresh(platform)
      } finally {
        setBusy(null)
      }
    },
    [platform, refresh]
  )

  const calib = overview?.calibration
  const activeConstants = calib?.active.constants ?? {}
  const defaults = calib?.history[0]?.constants ?? {}
  const calibrated = (calib?.active.version ?? 1) > 1
  const unlinkedClips = useMemo(
    () => overview?.clip_library.filter((c) => !c.linked) ?? [],
    [overview]
  )

  return (
    <div className="loop" style={{ borderRadius: '14px', minHeight: 'auto', padding: '28px 32px 40px' }}>
      {/* Platform Switcher Tabs */}
      <div
        style={{
          display: 'flex',
          gap: '10px',
          borderBottom: '1px solid var(--line)',
          paddingBottom: '16px',
          flexWrap: 'wrap',
          alignItems: 'center'
        }}
      >
        {(['instagram', 'youtube', 'tiktok'] as LoopPlatform[]).map((p) => {
          const pMeta = PLATFORM_META[p]
          const pOv = overviews[p]
          const isActive = platform === p
          return (
            <button
              key={p}
              type="button"
              onClick={() => {
                setPlatform(p)
                setShowConnect(false)
                setConnectMsg(null)
              }}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '8px',
                padding: '10px 16px',
                borderRadius: '8px',
                border: isActive ? '1px solid var(--amber)' : '1px solid var(--line)',
                background: isActive ? 'rgba(255, 178, 36, 0.12)' : 'var(--panel)',
                color: isActive ? 'var(--amber)' : 'var(--text)',
                fontFamily: 'var(--mono)',
                fontSize: '12px',
                fontWeight: isActive ? 700 : 500,
                cursor: 'pointer',
                transition: 'all 0.15s'
              }}
            >
              {pMeta.icon}
              <span>{pMeta.label}</span>
              <span
                className={`led ${pOv?.connected ? 'led-on' : 'led-off'}`}
                style={{ marginLeft: '4px' }}
                title={pOv?.connected ? `Connected as @${pOv.username}` : 'Not connected'}
              />
              {pOv?.linked?.length ? (
                <span style={{ fontSize: '10px', color: 'var(--dim)' }}>({pOv.linked.length})</span>
              ) : null}
            </button>
          )
        })}
      </div>

      {/* Connect Modal for Instagram (OAuth) or YouTube/TikTok (Handle/URL) */}
      {showConnect && platform === 'instagram' && (
        <IgModal
          onClose={() => {
            setShowConnect(false)
            void refresh('instagram')
          }}
        />
      )}
      {showConnect && platform !== 'instagram' && (
        <div className="modal-scrim" onClick={() => setShowConnect(false)}>
          <div className="modal ig-modal" onClick={(e) => e.stopPropagation()}>
            <header className="modal-head">
              <p className="audit-kicker">THE FEEDBACK LOOP · {meta.mediaNounUpper}</p>
              <button className="btn-ghost" onClick={() => setShowConnect(false)}>
                close ✕
              </button>
            </header>
            <p className="ig-intro">{meta.hint}</p>
            <div className="ig-form" style={{ marginTop: '16px' }}>
              <input
                placeholder={meta.placeholder}
                value={channelInput}
                onChange={(e) => setChannelInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && void handleConnectSocial()}
                className="mono"
                autoFocus
              />
              <button
                className="btn-primary"
                onClick={() => void handleConnectSocial()}
                disabled={connectBusy || !channelInput.trim()}
              >
                {connectBusy ? 'CONNECTING…' : 'CONNECT'}
              </button>
            </div>
            {connectMsg && <p className="ig-message mono">{connectMsg}</p>}
          </div>
        </div>
      )}

      {/* Manual Clip Picker Modal */}
      {pickerFor && (
        <div className="modal-scrim" onClick={() => setPickerFor(null)}>
          <div className="modal loop-picker" onClick={(e) => e.stopPropagation()}>
            <header className="modal-head">
              <p className="audit-kicker">LINK THIS {meta.mediaNounUpper.slice(0, -1)} TO A CLIP</p>
              <button className="btn-ghost" onClick={() => setPickerFor(null)}>
                close ✕
              </button>
            </header>
            <div className="loop-picker-media">
              {pickerFor.thumb && <img src={api.fileUrl(pickerFor.thumb)} alt="" />}
              <div>
                <p className="mono loop-dim">{fmtDate(pickerFor.posted_at)}</p>
                <p className="loop-caption">{pickerFor.caption || '(no caption)'}</p>
              </div>
            </div>
            {unlinkedClips.length === 0 && (
              <p className="loop-empty">Every rendered clip is already linked for {meta.label}.</p>
            )}
            <div className="loop-picker-grid">
              {unlinkedClips.map((clip: LoopClip) => (
                <button
                  key={`${clip.job_id}:${clip.clip_index}`}
                  className="loop-pick"
                  disabled={busy != null}
                  onClick={() => link(clip.job_id, clip.clip_index, pickerFor.media_id, 'manual')}
                >
                  {clip.thumb ? (
                    <img src={api.fileUrl(clip.thumb)} alt="" />
                  ) : (
                    <span className="loop-thumb-blank" />
                  )}
                  <span className="loop-pick-meta">
                    <span className="mono">
                      {clip.reels_score != null ? clip.reels_score.toFixed(0) : '—'}
                    </span>
                    <span>{clip.summary}</span>
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {loadError && (
        <section className="error-block">
          <span className="led led-err" />
          {loadError}
        </section>
      )}

      {!overview ? (
        <div style={{ padding: '24px 0', color: 'var(--dim)' }} className="mono">
          Loading {meta.label} feedback loop…
        </div>
      ) : (
        <>
          <header className="loop-head">
            <div className="loop-head-title">
              {!redesignedUI && <p className="audit-kicker">THE FEEDBACK LOOP · {meta.label.toUpperCase()}</p>}
              {redesignedUI ? <h3 className="loop-title">{meta.label}</h3> : <h1 className="loop-title">SCORE VS <span className="amber">REALITY.</span></h1>}
            </div>
            <div className="loop-head-status">
              {overview.connected ? (
                <>
                  <span className="mono loop-dim">
                    <span className="led led-on" /> @{overview.username} · synced{' '}
                    {fmtAgo(overview.last_synced_at)}
                  </span>
                  <button
                    className="btn-primary"
                    onClick={doSync}
                    disabled={syncing}
                    style={{
                      minHeight: '44px',
                      padding: '0 20px',
                      background: '#FFFFFF',
                      color: '#000000',
                      borderRadius: '9999px',
                      border: '1px solid #E4E4E7',
                      borderBottom: '2px solid #A1A1AA',
                      fontWeight: 700,
                      cursor: syncing ? 'not-allowed' : 'pointer'
                    }}
                  >
                    {syncing ? 'SYNCING…' : 'SYNC NOW'}
                  </button>
                  <button
                    className="btn-ghost"
                    onClick={() => void handleDisconnect()}
                    title={`Disconnect @${overview.username}`}
                  >
                    disconnect
                  </button>
                </>
              ) : (
                <button
                  className="btn-primary"
                  onClick={() => setShowConnect(true)}
                  style={{
                    minHeight: '44px',
                    padding: '0 20px',
                    background: '#FFFFFF',
                    color: '#000000',
                    borderRadius: '9999px',
                    border: '1px solid #E4E4E7',
                    borderBottom: '2px solid #A1A1AA',
                    fontWeight: 700,
                    cursor: 'pointer'
                  }}
                >
                  {meta.connectLabel}
                </button>
              )}
            </div>
          </header>
          {syncNote && <p className="loop-sync-note mono">{syncNote}</p>}

          {/* Advanced Collapsible Calibration Details */}
          <details className="loop-calib-details" style={{ margin: '18px 0', border: '1px solid #242424', borderRadius: '16px', background: '#0D0D0D', overflow: 'hidden' }}>
            <summary
              className="loop-calib-summary"
              style={{
                padding: '14px 18px',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                fontSize: '13px',
                fontWeight: 600,
                color: '#EDEDED',
                background: '#121212',
                userSelect: 'none'
              }}
            >
              <span>{redesignedUI ? 'Advanced settings' : `⚙ Advanced Research & Calibration Constants (v${calib?.active.version ?? 1})`}</span>
              <span style={{ fontSize: '12px', color: '#8E8E93' }}>
                {calibrated ? `${calib?.active.fitted_from_n} clips calibrated` : 'Research defaults'} ▾
              </span>
            </summary>
            <div style={{ padding: '16px 18px' }}>
              {/* Calibration strip */}
              <section className="loop-calib" style={{ margin: 0, border: 'none', background: 'transparent', padding: 0 }}>
                <div className="loop-calib-main">
                  <p className="loop-calib-head mono" style={{ color: '#8E8E93' }}>
                    CONSTANTS v{calib?.active.version ?? 1}
                    {calibrated
                      ? ` — calibrated from ${calib?.active.fitted_from_n} of your posted clips`
                      : ' — research defaults'}
                  </p>
                  <div className="loop-consts">
                    {Object.entries(activeConstants).map(([name, value]) => (
                      <span className="loop-const mono" key={name}>
                        {name}{' '}
                        <b className={value !== defaults[name] ? 'amber' : ''}>
                          ×{Number(value).toFixed(2)}
                        </b>
                        {value !== defaults[name] && (
                          <s className="loop-dim">×{Number(defaults[name] ?? 0).toFixed(2)}</s>
                        )}
                      </span>
                    ))}
                  </div>
                </div>
                <div className="loop-calib-side">
                  {overview.report.ready ? (
                    <p className="mono">
                      ρ <b className="amber">{overview.report.spearman_rho ?? '—'}</b>
                      {' · '}pairwise <b>{overview.report.pairwise_accuracy ?? '—'}</b>
                      {' · '}n={overview.report.pairs}
                    </p>
                  ) : (
                    <div className="loop-progress">
                      <p className="mono loop-dim">
                        {calib?.qualifying_outcomes ?? 0}/{calib?.threshold ?? 20} outcomes — calibration
                        applies automatically at {calib?.threshold ?? 20}
                      </p>
                      <div className="loop-progress-bar">
                        <div
                          style={{
                            width: `${Math.min(
                              100,
                              ((calib?.qualifying_outcomes ?? 0) / (calib?.threshold ?? 20)) * 100
                            )}%`
                          }}
                        />
                      </div>
                    </div>
                  )}
                  {(calib?.history.length ?? 0) > 1 && (
                    <button className="btn-ghost" onClick={() => setShowChangelog(!showChangelog)}>
                      {showChangelog ? 'hide' : 'show'} changelog
                    </button>
                  )}
                </div>
              </section>
              {showChangelog && calib && (
                <section className="loop-changelog" style={{ marginTop: '14px', borderTop: '1px solid #1F1F1F', paddingTop: '12px' }}>
                  {[...calib.history].reverse().map((v) => (
                    <p key={v.version} className="mono" style={{ fontSize: '11px', color: '#8E8E93' }}>
                      <b style={{ color: '#EDEDED' }}>v{v.version}</b> {v.note}
                      {v.pairwise_acc != null && ` · pairwise ${v.pairwise_acc}`}
                      {v.spearman_rho != null && ` · ρ ${v.spearman_rho}`}
                      {' — '}
                      {Object.entries(v.constants)
                        .map(([k, val]) => `${k} ×${Number(val).toFixed(2)}`)
                        .join(', ')}
                    </p>
                  ))}
                </section>
              )}
            </div>
          </details>

          {/* Unlinked tray */}
          {overview.connected && overview.unlinked.length > 0 && (
            <section className="loop-tray">
              <p className="loop-section-label mono">
                UNLINKED {meta.mediaNounUpper}{' '}
                <span className="loop-dim">— link them to clips so their numbers count</span>
              </p>
              <div className="loop-tray-scroll">
                {overview.unlinked.map((media) => (
                  <div className="loop-card" key={media.media_id}>
                    <div className="loop-card-media">
                      {media.thumb ? (
                        <img src={api.fileUrl(media.thumb)} alt="" />
                      ) : (
                        <span className="loop-thumb-blank" />
                      )}
                      <div className="loop-card-meta">
                        <p className="mono loop-dim">{fmtDate(media.posted_at)}</p>
                        <p className="loop-caption">{media.caption || '(no caption)'}</p>
                        {media.permalink && (
                          <button
                            className="btn-ghost"
                            onClick={() => window.open(media.permalink!, '_blank')}
                          >
                            open ↗
                          </button>
                        )}
                      </div>
                    </div>
                    {media.suggestion ? (
                      <div className="loop-suggest">
                        <div className="loop-suggest-pair">
                          {media.suggestion.clip_thumb ? (
                            <img src={api.fileUrl(media.suggestion.clip_thumb)} alt="" />
                          ) : (
                            <span className="loop-thumb-blank" />
                          )}
                          <div>
                            <p className="mono loop-dim">
                              match {(media.suggestion.confidence * 100).toFixed(0)}%
                              {media.suggestion.clip_reels_score != null &&
                                ` · scored ${media.suggestion.clip_reels_score.toFixed(0)}`}
                            </p>
                            <p className="loop-caption">{media.suggestion.clip_summary}</p>
                          </div>
                        </div>
                        <div className="loop-suggest-actions">
                          <button
                            className="btn-secondary"
                            disabled={busy === media.media_id}
                            onClick={() =>
                              link(
                                media.suggestion!.job_id,
                                media.suggestion!.clip_index,
                                media.media_id,
                                'match_confirmed'
                              )
                            }
                          >
                            ✓ confirm
                          </button>
                          <button
                            className="btn-ghost"
                            disabled={busy === media.media_id}
                            onClick={() =>
                              reject(
                                media.media_id,
                                media.suggestion!.job_id,
                                media.suggestion!.clip_index
                              )
                            }
                          >
                            not this
                          </button>
                        </div>
                      </div>
                    ) : (
                      <button className="btn-secondary" onClick={() => setPickerFor(media)}>
                        link a clip…
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Predicted vs actual scatter & table */}
          {overview.linked.length > 0 ? (
            <>
              <section className="loop-scatter-block">
                <p className="loop-section-label mono">
                  PREDICTED SCORE → ACTUAL VIEWS
                  <span className="loop-dim">
                    {' '}
                    — each marker is the {meta.mediaNoun.slice(0, -1)}'s own cover
                  </span>
                </p>
                <Scatter rows={overview.linked} scoreLabel={meta.scoreLabel} />
              </section>

              <section className="loop-table">
                <div className="loop-row loop-row-head mono">
                  <span className="loop-col-thumbs">clip / {meta.scoreLabel}</span>
                  <span className="loop-col-summary">moment</span>
                  <span className="loop-col-score">scored</span>
                  <span className="loop-col-views">views</span>
                  <span className="loop-col-detail">
                    {platform === 'instagram' ? 'reach · watch · skip' : 'likes · comments'}
                  </span>
                  <span className="loop-col-trend">trend</span>
                  <span className="loop-col-status" />
                </div>
                {overview.linked.map((row) => (
                  <div
                    className={`loop-row ${row.media_deleted ? 'loop-row-dead' : ''}`}
                    key={`${row.job_id}:${row.clip_index}:${row.media_id}`}
                  >
                    <span className="loop-col-thumbs">
                      {row.clip_thumb ? (
                        <img
                          src={api.fileUrl(row.clip_thumb)}
                          alt=""
                          title="your clip (hook frame)"
                        />
                      ) : (
                        <span className="loop-thumb-blank" />
                      )}
                      {row.ig_thumb && row.ig_thumb !== row.clip_thumb && (
                        <img
                          src={api.fileUrl(row.ig_thumb)}
                          alt=""
                          title="the cover viewers saw"
                        />
                      )}
                    </span>
                    <span className="loop-col-summary">
                      <p className="loop-caption">{row.summary || row.caption || row.media_id}</p>
                      <span className="loop-subchips mono">
                        {SUB_ABBR.map(([key, abbr]) =>
                          row.subscores?.[key] != null ? (
                            <span key={key} title={key}>
                              {abbr} {row.subscores[key].toFixed(1)}
                            </span>
                          ) : null
                        )}
                        <span className="loop-dim" title="scoring constants version">
                          v{row.config_version}
                        </span>
                      </span>
                    </span>
                    <span className="loop-col-score mono">
                      <b>{row.reels_score.toFixed(0)}</b>
                      <span className="loop-dim">{meta.scoreLabel}</span>
                    </span>
                    <span className="loop-col-views mono">
                      <b>{fmtViews(row.metrics?.views)}</b>
                      {row.metrics?.reach != null && (
                        <span className="loop-dim">{fmtViews(row.metrics.reach)} reach</span>
                      )}
                    </span>
                    <span className="loop-col-detail mono loop-dim">
                      {detailLabel(row, platform)}
                    </span>
                    <span className="loop-col-trend">
                      <Sparkline points={row.snapshots} />
                      <span className="mono loop-dim">
                        {row.snapshot_count} pull{row.snapshot_count === 1 ? '' : 's'}
                      </span>
                    </span>
                    <span className="loop-col-status">
                      {row.media_deleted ? (
                        <span className="mono loop-dim">deleted</span>
                      ) : row.settling ? (
                        <span
                          className="mono loop-settling"
                          title="Metrics stabilize within ~48h"
                        >
                          <span className="led led-half" /> settling
                        </span>
                      ) : (
                        <span className="led led-on" />
                      )}
                      {row.permalink && (
                        <button
                          className="btn-ghost"
                          onClick={() => window.open(row.permalink!, '_blank')}
                        >
                          ↗
                        </button>
                      )}
                      {row.media_id && (
                        <button
                          className="btn-ghost"
                          title="unlink"
                          disabled={busy === row.media_id}
                          onClick={() => unlink(row.media_id!)}
                        >
                          ✕
                        </button>
                      )}
                    </span>
                  </div>
                ))}
              </section>
            </>
          ) : (
            overview.connected && (
              <section className="loop-empty-state">
                <p>
                  No linked {meta.mediaNoun} yet. Export a clip, post it on {meta.shortLabel}, hit{' '}
                  <span className="mono">SYNC NOW</span> — it appears in the tray above, one click
                  links it, and its real numbers start reporting against the score.
                </p>
              </section>
            )
          )}
        </>
      )}
    </div>
  )
}
