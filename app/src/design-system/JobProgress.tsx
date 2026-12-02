import { useState } from 'react'
import { api } from '../api'
import type { ProjectLifecycle, ProjectLifecycleStage } from '../types'
import { jobPhases, phaseForStage } from './jobPhases'
import { safeUserMessage } from './redesign'

export function JobProgress({ lifecycle, stages, onBack, onDelete, onRetry }: {
  lifecycle: ProjectLifecycle
  stages: ProjectLifecycleStage[]
  onBack: () => void
  onDelete: () => Promise<void>
  onRetry?: () => void
}) {
  const [retrying, setRetrying] = useState(false)
  const [actionError, setActionError] = useState('')
  const [posterFailed, setPosterFailed] = useState(false)
  const failed = lifecycle.status === 'failed'
  const done = lifecycle.status === 'done'
  const failure = phaseForStage(stages.find(stage => stage.state === 'failed')?.id ?? lifecycle.current_stage)
  const active = stages.find(stage => stage.state === 'active')
  const progress = active?.progress ?? lifecycle.progress
  const projectLink = `#project/${encodeURIComponent(lifecycle.job_id)}/clips`

  async function retry() {
    setRetrying(true)
    setActionError('')
    try {
      await api.resumeJob(lifecycle.job_id)
      onRetry?.()
    } catch (error) {
      setActionError(safeUserMessage(error instanceof Error ? error.message : null, 'Could not retry. Try again in a moment.'))
      setRetrying(false)
    }
  }
  return <main className="cz-lifecycle">
    <button type="button" className="cz-quiet" onClick={onBack}>Back to projects</button>
    <header className="cz-lifecycle-header">
      {!posterFailed && <img alt="" src={lifecycle.thumbnail_url || `/api/jobs/${encodeURIComponent(lifecycle.job_id)}/thumbnail`} onError={() => setPosterFailed(true)} />}
      <div><p className="cz-muted">{done ? 'Ready' : failed ? 'Failed' : lifecycle.status === 'waiting_for_worker' ? 'Waiting for downloader' : 'Processing'}</p>
        <h1>{lifecycle.title || 'Untitled project'}</h1>
        {lifecycle.clip_count > 0 && <a href={projectLink}>{lifecycle.clip_count} {lifecycle.clip_count === 1 ? 'clip ready' : 'clips ready'}</a>}
      </div>
    </header>
    {failed && <p role="alert" className="cz-error">{failure?.failure || 'This project stopped before finishing.'}</p>}
    {actionError && <p role="alert" className="cz-error">{actionError}</p>}
    <section className="cz-progress-card" aria-label="Project progress">
      <h2>Project progress</h2>
      <ol>{jobPhases.map(phase => {
        const items = stages.filter(stage => phaseForStage(stage.id) === phase)
        if (!items.length) return null
        const state = items.some(stage => stage.state === 'failed') ? 'Failed'
          : items.some(stage => stage.state === 'active') ? 'In progress'
          : items.every(stage => ['completed', 'skipped'].includes(stage.state)) ? 'Complete'
          : 'Waiting'
        return <li key={phase.name} data-phase-state={state}>
          <div><strong>{phase.name}</strong><span>{state}</span></div>
          {state === 'In progress' && typeof progress === 'number' && progress >= 0 && progress <= 1 && <progress max="1" value={progress} aria-label={`${phase.name} progress`} />}
        </li>
      })}</ol>
      <div className="cz-progress-actions">
        {failed && <button type="button" className="cz-primary" disabled={retrying} onClick={() => void retry()}>{retrying ? 'Retry requested…' : 'Retry project'}</button>}
        {(failed || done) && <button type="button" className="cz-quiet" onClick={() => {
          if (confirm('Delete this project and its generated clips?')) void onDelete().catch(() => setActionError('Could not delete this project.'))
        }}>Delete project</button>}
      </div>
      <details><summary>Technical details</summary>
        <ul>{stages.map(stage => <li key={stage.id}>{stage.label} · {stage.state}{stage.error ? ` · ${safeUserMessage(stage.error, 'See the local job log for details.')}` : ''}</li>)}</ul>
      </details>
    </section>
  </main>
}
