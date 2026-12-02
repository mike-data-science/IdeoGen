import { JobProof } from '../design-system/JobProof'
import { designCopy, redesignedUI } from '../design-system/redesign'
import { useState } from 'react'
import type { TemplateCategory, TemplateId } from './types'
import { listTemplates } from './templateRegistry'
import { TemplateMotionPreview, templateMotionPoster } from './TemplateMotionPreview'
import { studioTabHash } from '../studioRoutes'
import { WorkspaceHeading } from '../components/WorkspacePanels'
import StudioSidebarLayout from '../components/StudioSidebar'
import '../styles/media-gallery.css'

interface Props { onSelectTemplate: (templateId: string) => void; proofJobId?: string; projectCount?:number }

const categories: { id: TemplateCategory; label: string }[] = [
  { id: 'all', label: 'All formats' }, { id: 'clipping', label: 'Clipping & gaming' },
  { id: 'football', label: 'Football' }, { id: 'kinetic', label: 'Motion' }, { id: 'story', label: 'Stories' },
]

const examples = [
  { id: 'football-spotlight', label: 'Football', still: '/showcase-media/frames/football-source.webp', stillLabel: 'Match footage', headline: 'Keep the play in frame', description: 'Frame the player and the decisive action for a vertical highlight.' },
  { id: 'stream-reframe', label: 'Gaming', still: '/showcase-media/frames/gaming-recording.webp', stillLabel: 'Stream footage', headline: 'Give gameplay its own frame', description: 'Put the facecam and gameplay in separate panels.' },
  { id: 'podcast-cohost', label: 'Interview', still: '/showcase-media/frames/interview-source.webp', stillLabel: 'Wide interview', headline: 'Bring the speaker forward', description: 'See how captions and framing shape a conversation clip.' },
  { id: 'kinetic-viral', label: 'Motion', still: '/showcase-media/frames/kinetic.webp', stillLabel: 'Example frame', headline: 'Make the words move', description: 'See animated type emphasize key moments in the clip.' },
  { id: 'character-story', label: 'Story', still: '/showcase-media/frames/story.webp', stillLabel: 'Example frame', headline: 'Build a story with characters', description: 'Preview the character, backdrop, and captions together.' },
] satisfies Array<{ id: TemplateId; label: string; still: string; stillLabel: string; headline: string; description: string }>

export function CatalogPage({ onSelectTemplate, proofJobId,projectCount=0 }: Props) {
  const [category, setCategory] = useState<TemplateCategory>('all')
  const templates = listTemplates('all')
  const visible = category === 'all' ? templates : templates.filter((item) => item.category === category)
  const [exampleIndex, setExampleIndex] = useState(redesignedUI ? 1 : 0)
  const example = examples[exampleIndex]
  const navigate = (target: string) => {
    if (target === 'templates') { setCategory('all'); return }
    const hash = target === 'video_intelligence' ? '#video-intelligence/library' : studioTabHash(target)
    if (hash) window.location.hash = hash
  }

  return <StudioSidebarLayout currentTab="templates" projectCount={projectCount} onNavigate={navigate} onNewVideo={()=>navigate('home')}><div className="catalog-shell media-gallery-theme creative-catalog">
    <main className="catalog-main-content">
      <WorkspaceHeading title="Templates" description="Watch a preview and pick a format for your footage." />
      {redesignedUI && <section className="cz-catalog-start cz-info"><div><h2>Clip a long video</h2><p>Turn a recording into short clips with your chosen layout and look.</p></div><a className="pc-button" href="#home">Try with your video</a></section>}
      <section className="format-showcase workspace-panel" aria-labelledby="format-showcase-title">
        <div className="format-showcase-copy">
          {redesignedUI && <p className="cz-format-status" data-available={example.id === 'stream-reframe'}>{example.id === 'stream-reframe' ? designCopy.available : designCopy.preview}</p>}
          <h2 id="format-showcase-title">{example.headline}</h2>
          <p>{example.description}</p>
          <div className="workspace-filter-bar" aria-label="Featured examples">
            {examples.map((item, index) => (
              <button key={item.id} type="button" aria-pressed={index === exampleIndex} onClick={() => setExampleIndex(index)}>{item.label}</button>
            ))}
          </div>
          {redesignedUI && example.id === 'stream-reframe'
            ? <a className="btn-nav-new-video" href="#template/stream-reframe/2">Try with your video</a>
            : <button type="button" className="btn-nav-new-video" onClick={() => onSelectTemplate(example.id)}>{redesignedUI ? 'Explore preview' : `Open ${example.label.toLowerCase()} format ↗`}</button>}
        </div>
        <div className="format-showcase-media" data-rights="internal_only">
          <figure><img src={example.still} alt="" /><figcaption>{example.stillLabel}</figcaption></figure>
          <span className="format-showcase-arrow" aria-hidden="true">→</span>
          <figure><TemplateMotionPreview key={example.id} id={example.id} title={example.label} /><figcaption>Vertical preview</figcaption></figure>
        </div>
      </section>
      <section className="catalog-section" aria-labelledby="catalog-formats-title">
        <div className="gallery-section-head"><div><h2 id="catalog-formats-title">Browse formats</h2><p>Try a live gaming setup or explore the other formats with example footage.</p></div></div>
        <div className="catalog-filters" aria-label="Filter formats">{categories.map((item) => <button key={item.id} type="button" aria-pressed={category === item.id} className={category === item.id ? 'is-active' : ''} onClick={() => setCategory(item.id)}>{item.label}</button>)}</div>
        <div className="catalog-grid">
          {visible.map(item => (
            <button type="button" className="catalog-card" key={item.id} onClick={() => onSelectTemplate(item.id)}>
              <span className="catalog-card-image" data-rights="internal_only">
                <img src={templateMotionPoster(item.id)} alt="" loading="lazy" />
              </span>
              <span className="catalog-card-copy">
                <span className="catalog-card-meta">{redesignedUI ? (item.id === 'stream-reframe' ? designCopy.available : designCopy.preview) : item.categoryLabel} · {item.aspectRatio}</span>
                <strong>{item.shortTitle}</strong>
                <span>{redesignedUI && item.id !== 'stream-reframe' ? 'Explore an example edit in this format.' : item.description}</span>
                <span className="catalog-card-open">{redesignedUI ? (item.id === 'stream-reframe' ? 'View format' : 'Explore preview') : 'View format'} <span aria-hidden="true">↗</span></span>
              </span>
            </button>
          ))}
        </div>
      </section>
      {redesignedUI && proofJobId && <JobProof jobId={proofJobId} />}
    </main>
  </div></StudioSidebarLayout>
}
export default CatalogPage
