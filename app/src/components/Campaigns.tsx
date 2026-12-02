import { useEffect, useState } from 'react'
import { api } from '../api'
import type { Campaign, CampaignFull, CampaignVideo } from '../types'
import { WorkspaceHeading } from './WorkspacePanels'
import CampaignDiscovery from './CampaignDiscovery'
import './CampaignsNavigation.css'
import { isDemoMode } from '../demo/transport'

type Video = CampaignVideo & { thumbnail_path?: string; transcript_excerpt?: string; clip_count?: number }

export default function Campaigns({ onOpenProject }: { onOpenProject: (jobId: string) => void }) {
  const [section, setSection] = useState<'discover' | 'workspace'>('discover')
  return <section className="campaigns-page">
    <nav className="campaigns-navigation" aria-label="Campaign sections">
      <button type="button" aria-pressed={section === 'discover'} onClick={() => setSection('discover')}>Discover campaigns</button>
      <button type="button" aria-pressed={section === 'workspace'} onClick={() => setSection('workspace')}>My campaigns</button>
    </nav>
    {section === 'discover' ? <>{isDemoMode() && <p className="campaigns-demo-note">Design preview · live collection is off. Open My campaigns to explore the sample projects.</p>}<CampaignDiscovery /></> : <CampaignWorkspace onOpenProject={onOpenProject} />}
  </section>
}

function CampaignWorkspace({ onOpenProject }: { onOpenProject: (jobId: string) => void }) {
  const [campaigns, setCampaigns] = useState<Campaign[]>([])
  const [active, setActive] = useState<CampaignFull | null>(null)
  const [video, setVideo] = useState<Video | null>(null)
  const [loading, setLoading] = useState(true)
  const [opening, setOpening] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    api.listCampaigns()
      .then(items => { if (active) setCampaigns(items) })
      .catch(() => { if (active) setError('Could not load campaigns. Reload the page to retry.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  async function openCampaign(id: string) {
    setError(null)
    setOpening(id)
    try {
      setActive(await api.getCampaign(id))
    } catch {
      setError('Could not open this campaign. Try again.')
    } finally {
      setOpening(null)
    }
  }

  if (video) {
    const { job_id, video_url } = video
    return (
      <section className="workspace-campaigns">
        <button type="button" className="workspace-action workspace-campaign-back" onClick={() => setVideo(null)}>‹ {active?.name || 'Videos'}</button>
        <WorkspaceHeading title={video.title || 'Campaign video'} description={video.channel || 'Source video'} />
        <div className="workspace-panel campaign-video-detail">
          {video.thumbnail_path && <img className="campaign-detail-thumb" src={api.fileUrl(video.thumbnail_path)} alt="" />}
          <div className="campaign-video-facts">
            {video.duration_sec != null && <span>{Math.round(video.duration_sec)}s</span>}
            {video.clip_count != null && <span>{video.clip_count} clips</span>}
          </div>
          {video.transcript_excerpt && <article><h2>Transcript excerpt</h2><p>{video.transcript_excerpt}</p></article>}
          <div className="campaign-detail-actions">
            {job_id && <button type="button" className="new-primary" onClick={() => onOpenProject(job_id)}>Open project</button>}
            {/^(https?:\/\/)/i.test(video_url) && <a className="workspace-action" href={video_url} target="_blank" rel="noreferrer">Open source ↗</a>}
          </div>
        </div>
      </section>
    )
  }

  if (active) {
    const videos: Video[] = active.videos || []
    return (
      <section className="workspace-campaigns">
        <button type="button" className="workspace-action workspace-campaign-back" onClick={() => setActive(null)}>‹ All campaigns</button>
        <WorkspaceHeading title={active.name} description={active.description || `${videos.length} source videos`} />
        {videos.length ? (
          <div className="campaign-video-grid">
            {videos.map(item => (
              <button key={item.id} type="button" className="campaign-video-card" onClick={() => setVideo(item)}>
                <div className="campaign-video-preview">{item.thumbnail_path
                  ? <img src={api.fileUrl(item.thumbnail_path)} alt="" loading="lazy" />
                  : <span aria-hidden="true">▶</span>}</div>
                <div><b>{item.title || item.video_url || 'Untitled video'}</b><p>{item.channel || 'Campaign source'}</p></div>
              </button>
            ))}
          </div>
        ) : <p className="workspace-panel">This campaign has no source videos yet.</p>}
      </section>
    )
  }

  return (
    <section className="workspace-campaigns">
      <WorkspaceHeading title="Campaigns" description="Browse source videos and clips grouped by campaign."
        action={<a className="workspace-action" href="#clips">Browse projects ↗</a>} />
      {error && <p role="alert" className="workspace-panel">{error}</p>}
      {loading ? <p role="status" className="workspace-panel">Loading campaigns…</p> : campaigns.length > 0 ? (
        <div className="campaign-grid">
          {campaigns.map(item => (
            <button key={item.id} type="button" className="campaign-card" disabled={opening !== null} onClick={() => void openCampaign(item.id)}>
              <span className="campaign-card-mark" aria-hidden="true">{item.name.slice(0, 1).toUpperCase()}</span>
              <span>
                <b>{item.name}</b>
                {item.description && <p>{item.description}</p>}
                <small>{opening === item.id ? 'Opening…' : `${item.video_count ?? 0} videos · ${item.clip_count ?? 0} clips`}</small>
              </span>
            </button>
          ))}
        </div>
      ) : !error && <div className="workspace-panel"><h2>No campaigns yet</h2><p>Open Projects to review your source videos and generated clips.</p></div>}
    </section>
  )
}
