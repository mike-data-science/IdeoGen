import { useState, type ReactNode } from 'react'
import type { JobSummary } from '../types'
import '../styles/workspace-panels.css'

export function WorkspaceHeading({ title, description, action }: {
  title: string
  description: string
  action?: ReactNode
}) {
  return (
    <header className="workspace-heading">
      <div><h1>{title}</h1><p>{description}</p></div>
      {action}
    </header>
  )
}

const shortcuts = [
  { href: '#templates', title: 'Choose a format', description: 'Compare layouts and examples.', image: 'football-edit.webp' },
  { href: '#clips', title: 'Review your clips', description: 'Open projects and download clips.', image: 'interview-payoff.webp' },
  { href: '#analytics', title: 'Track performance', description: 'See views from connected channels.', image: null },
]

export function WorkspaceShortcuts() {
  return (
    <section className="workspace-shortcuts" aria-labelledby="workspace-shortcuts-title">
      <h2 id="workspace-shortcuts-title">Keep creating</h2>
      <div className="workspace-shortcut-grid">
        {shortcuts.map(item => (
          <a key={item.href} href={item.href} className="workspace-shortcut">
            <span className="workspace-shortcut-art" aria-hidden="true">
              {item.image ? <img src={`/showcase-media/frames/${item.image}`} alt="" loading="lazy" /> : <span className="workspace-chart-mark">▂▅▇</span>}
            </span>
            <span><strong>{item.title}</strong><small>{item.description}</small></span>
            <span className="workspace-shortcut-arrow" aria-hidden="true">↗</span>
          </a>
        ))}
      </div>
    </section>
  )
}

const monthLabel = new Intl.DateTimeFormat(undefined, { month: 'long', year: 'numeric' })
const dateLabel = new Intl.DateTimeFormat(undefined, { dateStyle: 'full' })
const weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

export function WorkspaceCalendar({ jobs, onOpenJob }: {
  jobs: JobSummary[]
  onOpenJob: (id: string) => void
}) {
  const [selected, setSelected] = useState(() => new Date())
  const today = new Date()
  const year = selected.getFullYear()
  const month = selected.getMonth()
  const firstDay = (new Date(year, month, 1).getDay() + 6) % 7
  const days = new Date(year, month + 1, 0).getDate()
  const ready = jobs.filter(job => job.clip_count > 0).slice(0, 3)

  return (
    <section>
      <WorkspaceHeading title="Content Calendar" description="Review dates and find clips to prepare for release."
        action={<a className="workspace-action" href="#integrations">Manage connections ↗</a>} />
      <div className="workspace-calendar">
        <div className="workspace-panel">
          <div className="workspace-calendar-toolbar">
            <h2 aria-live="polite">{monthLabel.format(selected)}</h2>
            <div>
              <button type="button" aria-label="Previous month" onClick={() => setSelected(new Date(year, month - 1, 1))}>‹</button>
              <button type="button" onClick={() => setSelected(new Date())}>Today</button>
              <button type="button" aria-label="Next month" onClick={() => setSelected(new Date(year, month + 1, 1))}>›</button>
            </div>
          </div>
          <div className="workspace-calendar-days" aria-label="Month days">
            {weekdays.map(day => <span key={day}>{day}</span>)}
            {Array.from({ length: firstDay }, (_, index) => <span key={`blank-${index}`} aria-hidden="true" />)}
            {Array.from({ length: days }, (_, index) => {
              const date = new Date(year, month, index + 1)
              return (
                <button key={index} type="button" aria-label={dateLabel.format(date)}
                  aria-current={date.toDateString() === today.toDateString() ? 'date' : undefined}
                  aria-pressed={index + 1 === selected.getDate()} onClick={() => setSelected(date)}>
                  {index + 1}
                </button>
              )
            })}
          </div>
        </div>
        <aside className="workspace-panel workspace-agenda">
          <h2>{dateLabel.format(selected)}</h2>
          <p>Publishing schedules aren’t connected to this workspace.</p>
          {ready.length > 0 && <>
            <h3>Projects with clips</h3>
            <ul>{ready.map(job => (
              <li key={job.id}><button type="button" onClick={() => onOpenJob(job.id)}>
                <strong>{job.title || 'Untitled project'}</strong><span>{job.clip_count} {job.clip_count === 1 ? 'clip' : 'clips'}</span>
              </button></li>
            ))}</ul>
          </>}
          <a className="workspace-action" href="#clips">Browse projects ↗</a>
        </aside>
      </div>
    </section>
  )
}
