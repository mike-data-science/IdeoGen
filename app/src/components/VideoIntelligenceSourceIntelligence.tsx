import { useState } from 'react'
import type { IntelligenceGroup, LibraryAnalysisStatus, SourceIntelligence } from '../types'
import { duration } from './VideoIntelligenceLibrary'

const date = (seconds: number | null) => seconds == null ? 'Unknown date' : new Date(seconds * 1000).toLocaleString()

function Summary({ groups, onInspect }: { groups: IntelligenceGroup[]; onInspect: (panel: string) => void }) {
  return <div className="vi-intelligence-groups">{groups.map(group => <section key={group.label}><h3>{group.label}</h3><dl>{group.items.map(item => <div key={item.label}>
    <dt>{item.label}</dt><dd><strong>{item.value}</strong><span className="pc-meta">{item.evidence_class === 'human' ? 'Human-labeled' : item.evidence_class.charAt(0).toUpperCase() + item.evidence_class.slice(1)}{typeof item.confidence === 'number' && Number.isFinite(item.confidence) ? ` · Confidence ${item.confidence}` : ''}</span>
      {(item.method || item.artifact) && <span className="pc-meta" title={[item.method, item.artifact].filter(Boolean).join(' · ')}>{item.method || item.artifact}</span>}
      {item.evidence_class !== 'unknown' && <button className="pc-button" onClick={() => onInspect(item.inspect)}>Inspect {item.inspect.toLowerCase()}</button>}</dd>
  </div>)}</dl></section>)}</div>
}

type Props = { mode: 'Intelligence' | 'Runs'; data: SourceIntelligence | null; error: string; status: LibraryAnalysisStatus | null; busy: boolean; onReload: () => void; onRetry: () => void; onInspect: (panel: string) => void }

export default function VideoIntelligenceSourceIntelligence({ mode, data, error, status, busy, onReload, onRetry, onInspect }: Props) {
  const [selected, setSelected] = useState<string | null>(null)
  const [limit, setLimit] = useState(10)
  const active = ['queued', 'running'].includes(status?.status || '')
  const run = data?.runs.find(value => value.analysis_run_id === selected)
  const failure = data?.runs.find(value => value.analysis_run_id === status?.latest_run?.analysis_run_id)?.failure
  return <section className="vi-intelligence-panel" aria-label={mode === 'Runs' ? 'Analysis runs' : 'Source intelligence'}>
    <header><h2>{mode === 'Runs' ? 'Analysis runs' : 'Source intelligence'}</h2>{data?.retry_supported && !active && <button className="pc-button" disabled={busy} onClick={onRetry}>{busy ? 'Starting…' : 'Retry analysis'}</button>}</header>
    {status?.status === 'failed' && <div className="vi-intelligence-notice" role="alert"><p>{failure?.summary || status.error_summary || 'The latest analysis attempt failed.'}</p>{status.has_usable_previous_analysis && <><p>Previous analysis is available. {status.dna_run_id ? 'DNA remains attached to its original run.' : 'Cached evidence remains available.'}</p><button className="pc-button" onClick={() => { setSelected(status.dna_run_id || null); onInspect('Intelligence') }}>Use previous analysis</button></>}</div>}
    {error && <div role="alert"><p>{error}</p><button className="pc-button" onClick={onReload}>Reload source intelligence</button></div>}
    {!data && !error ? <p role="status">Loading {mode === 'Runs' ? 'run history' : 'source intelligence'}…</p> : data && <div className="vi-intelligence-body">
      {mode === 'Intelligence' ? <>
        <p className="pc-meta">{data.summary_origin === 'persisted_dna' ? `Persisted DNA · schema ${status?.dna_schema_version ?? data.status.dna_schema_version}` : 'Cached evidence · no persisted DNA snapshot'}</p>
        {data.summary.length ? <Summary groups={data.summary} onInspect={onInspect} /> : <p>No readable source summary is available. Unknown evidence is preserved.</p>}
        {data.limitations.length > 0 && <details><summary>Coverage and limitations</summary><ul>{data.limitations.map(value => <li key={value}>{value}</li>)}</ul></details>}
        <details><summary>Technical source evidence</summary><p className="pc-meta">Read cached artifacts only. Missing artifacts remain unavailable; no analysis runs on opening them.</p><div className="vi-learning-actions">{['source_analysis', 'curves', 'events', 'scenes'].map(artifact => <a key={artifact} className="pc-button" href={`/api/video-intelligence/library/${encodeURIComponent(data.source_identity_id)}/source-artifacts/${artifact}`} target="_blank" rel="noreferrer">Open {artifact.replaceAll('_', ' ')} artifact</a>)}</div></details>
        <p className="pc-meta">Observed: recorded signal/detector evidence. Inferred: derived interpretation. Human-labeled: human judgment. Generated: editing output. Unknown: unsupported or missing. Detector evidence is not ground truth.</p>
      </> : <>
        {active && <p role="status">{status?.status === 'queued' ? 'Queued' : 'Running'}{status?.current_stage ? ` · ${status.current_stage.replaceAll('_', ' ')}` : ''}{status?.progress != null ? ` · ${Math.round(status.progress * 100)}% of stage` : ''}</p>}
        {status?.current_run && <details><summary>Current run · {date(status.current_run.created_at)}</summary><code>{status.current_run.analysis_run_id}</code></details>}
        <p className="pc-meta">Latest attempt and DNA owner may differ. Older snapshots are preserved.</p>
        {!data.runs.length ? <p>No recorded runs for this source. Cached historical evidence may still be available; no run history has been invented.</p> : <ol className="vi-run-list">{data.runs.slice(0, limit).map(value => <li key={value.analysis_run_id}>
          <button className="vi-run-select" aria-expanded={selected === value.analysis_run_id} onClick={() => setSelected(selected === value.analysis_run_id ? null : value.analysis_run_id)}><span>{date(value.created_at)}</span><strong>{value.status}</strong><span className="pc-meta">{value.analysis_run_id === status?.latest_run?.analysis_run_id ? 'Latest · ' : ''}{value.analysis_run_id === status?.latest_successful_run?.analysis_run_id ? 'Latest successful · ' : ''}{value.analysis_run_id === status?.dna_run_id ? 'DNA owner · ' : ''}Analyzer {value.analyzer_version} · DNA {value.dna_availability}</span></button>
          {selected === value.analysis_run_id && run && <div className="vi-run-detail"><dl><div><dt>Version</dt><dd>DNA schema {run.schema_version} · Pipeline {run.pipeline_version}</dd></div>{run.duration_s != null && <div><dt>Source duration</dt><dd>{duration(run.duration_s)}</dd></div>}<div><dt>Completed</dt><dd>{date(run.completed_at)}</dd></div></dl>
            <dl>{Object.entries(run.evidence_availability).map(([name, value]) => <div key={name}><dt>{name.charAt(0).toUpperCase() + name.slice(1)}</dt><dd>{value === 'available' ? 'Recorded in snapshot' : value === 'missing' ? 'Not recorded in snapshot' : 'Historical ownership unknown'}</dd></div>)}</dl>
            {run.failure && <p role="alert">{run.failure.summary}{run.failure.stage ? ` Stage: ${run.failure.stage}.` : ''}</p>}
            {run.stage_states.length > 0 && <><p className="pc-meta">Latest job attempt stages; historical stage timing is not reconstructed.</p><ul>{run.stage_states.map(stage => <li key={stage.stage}>{stage.stage.replaceAll('_', ' ')} · {stage.status}</li>)}</ul></>}
            {run.summary.length > 0 && <details><summary>Snapshot evidence</summary><Summary groups={run.summary} onInspect={onInspect} /><p className="pc-meta">Inspect opens current cached evidence; it does not select a historical evidence version.</p></details>}
            <details><summary>Technical details and provenance</summary><dl><div><dt>Run</dt><dd><code>{run.analysis_run_id}</code></dd></div><div><dt>Job</dt><dd><code>{run.job_id}</code></dd></div>{run.config_fingerprint && <div><dt>Configuration</dt><dd><code>{run.config_fingerprint}</code></dd></div>}{Object.entries(run.provenance).map(([name, fields]) => <div key={name}><dt>{name.replaceAll('_', ' ')}</dt><dd>{Object.entries(fields).filter(([, value]) => value != null).map(([key, value]) => `${key.replaceAll('_', ' ')}: ${value}`).join(' · ') || 'Unknown'}</dd></div>)}</dl></details>
          </div>}
        </li>)}</ol>}
        {data.runs.length > limit && <button className="pc-button" onClick={() => setLimit(value => value + 10)}>Show more runs</button>}
      </>}
    </div>}
  </section>
}
