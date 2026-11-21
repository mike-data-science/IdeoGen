import { useRef, type ReactNode, type Ref } from 'react'
import type { JobSummary } from '../types'
import { JobProof } from './JobProof'
import { designCopy } from './redesign'

interface WorkspaceHomeProps {
  jobs: JobSummary[]
  source: string
  inputRef: Ref<HTMLInputElement>
  running: boolean
  error?: string
  onChangeSource: (value: string) => void
  onContinue: () => void
  onUpload: (file: File) => void
  onEdit: () => void
  renderProjects: (jobs: JobSummary[]) => ReactNode
}

export function WorkspaceHome({ jobs, source, inputRef, running, error, onChangeSource, onContinue, onUpload, onEdit, renderProjects }: WorkspaceHomeProps) {
  const proofJob = jobs.find(job => job.status === 'done' && job.clip_count > 0)
  const upload = useRef<HTMLInputElement>(null)
  return <div className="cz-home">
    <section className="cz-launcher" aria-labelledby="cz-home-title">
      <h1 id="cz-home-title">Make the moment<br />worth watching.</h1>
      <p>Turn a long video into short clips you can review, edit and share.</p>
      <form className="cz-launch-form" onSubmit={event => { event.preventDefault(); onContinue() }}>
        <label htmlFor="cz-source-link">Video link</label>
        <div className="cz-launch-input">
          <input id="cz-source-link" ref={inputRef} type="url" placeholder="Paste a video link" value={source}
            onChange={event => onChangeSource(event.target.value)} disabled={running} required />
          <button className="cz-primary" disabled={running || !source.trim()}>Continue</button>
        </div>
        <input ref={upload} type="file" accept="video/*" hidden onChange={event => {
          const file = event.currentTarget.files?.[0]
          if (file) onUpload(file)
          event.currentTarget.value = ''
        }} />
        <button type="button" className="cz-quiet" onClick={() => upload.current?.click()} disabled={running}>Upload a video file</button>
        {error && <p role="alert" className="cz-error">{error}</p>}
        {running && <p role="status">Generating clips. Follow the project for updates.</p>}
      </form>
      <div className="cz-launch-shortcuts" aria-label="Ways to create">
        <button type="button" onClick={() => document.getElementById('cz-source-link')?.focus()}>Clip a long video</button>
        <a href="#templates">Use a template</a>
        <button type="button" onClick={onEdit}>Open editor</button>
      </div>
    </section>
    {proofJob && <JobProof jobId={proofJob.id} />}
    {jobs.length > 0 && <section className="cz-home-section">
      <header><h2>Continue editing</h2><a href="#clips">All projects</a></header>
      {renderProjects(jobs.slice(0, 3))}
    </section>}
    <section className="cz-home-section">
      <header><h2>Formats</h2><a href="#templates">All templates</a></header>
      <div className="cz-format-list">
        <a href="#template/stream-reframe/1"><small>{designCopy.available}</small><strong>Stream Reframe</strong><span>Give the facecam and gameplay their own space.</span></a>
        <a href="#templates"><small>{designCopy.preview}</small><strong>Explore other formats</strong><span>Browse examples for sports, interviews, motion and stories.</span></a>
      </div>
    </section>
  </div>
}
