import type { JobSummary } from '../types'
import './DashboardStories.css'

const categories = [
  { id: 'kinetic-viral', label: 'Clipping', source: 'interview-hook.webp', clips: ['interview-vertical.webp', 'interview.webp', 'interview-vertical.webp'] },
  { id: 'stream-reframe', label: 'Gaming', source: 'gaming-recording.webp', clips: ['gaming-split.webp', 'gaming-split.webp', 'gaming-split.webp'] },
  { id: 'podcast-cohost', label: 'Podcasts', source: 'interview-source.webp', clips: ['interview-vertical.webp', 'interview.webp', 'interview-vertical.webp'] },
]

export function DashboardStories({ jobs, onOpen }: { jobs: JobSummary[]; onOpen: (id: string) => void }) {
  const featured = jobs.find(job => job.status === 'done' && job.clip_count > 0 && job.thumbnail_url)

  return <section className={`dashboard-stories${featured ? '' : ' dashboard-stories--solo'}`} aria-label="Continue creating">
    {featured && <button className="dashboard-feature" type="button" onClick={() => onOpen(featured.id)}>
      <img src={featured.thumbnail_url!} alt="" />
      <span className="dashboard-feature-shade" aria-hidden="true" />
      <span className="dashboard-feature-top"><span>Continue editing</span><span className="dashboard-ready-dot">Ready to review</span></span>
      <span className="dashboard-feature-copy">
        <strong>{featured.title}</strong>
        <span>{featured.clip_count} {featured.clip_count === 1 ? 'clip' : 'clips'}</span>
        <span className="dashboard-feature-action">Open project <span aria-hidden="true">↗</span></span>
      </span>
    </button>}
    <div className="dashboard-category-list" aria-label="Categories">
      {categories.map(category => <a key={category.id} href={`#template/${category.id}/1`} className="dashboard-category-card">
        <span className="dashboard-category-example" aria-hidden="true">
          <span className="dashboard-category-source"><img src={`/showcase-media/frames/${category.source}`} alt="" loading="lazy" /></span>
          <svg className="dashboard-category-flow" viewBox="0 0 24 24" fill="none"><path d="M3 12h17m-6-6 6 6-6 6" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" /></svg>
          <span className="dashboard-category-clips">{category.clips.map((image, index) => <span className="dashboard-category-portrait" key={index}><img src={`/showcase-media/frames/${image}`} alt="" loading="lazy" /><span>{String(index + 1).padStart(2, '0')}</span></span>)}</span>
        </span>
        <span className="dashboard-category-footer">
          <strong className="dashboard-category-label">{category.label}</strong>
          <span className="dashboard-category-arrow" aria-hidden="true">↗</span>
        </span>
      </a>)}
    </div>
  </section>
}
