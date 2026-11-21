import { useEffect, useRef, useState } from 'react'
import { dataset } from './dataset/client'
import type { BackupStatusV2 } from './dataset/types'
import './BackupPanel.css'

const labels: Record<string, string> = { CREATING_SNAPSHOT: 'Creating snapshot', VALIDATING: 'Validating snapshot', UPLOADING: 'Uploading', VERIFYING_REMOTE: 'Verifying remote objects', VERIFYING_RESTORE: 'Checking restore', VERIFIED: 'Verified', FAILED: 'Failed' }
const size = (value: number | null | undefined) => value == null ? 'Unknown' : value >= 1024 ** 3 ? `${(value / 1024 ** 3).toFixed(2)} GiB` : `${(value / 1024 ** 2).toFixed(1)} MiB`
const date = (value?: string) => value ? new Date(value).toLocaleString() : 'Not recorded'

export default function BackupPanel() {
  const [value, setValue] = useState<BackupStatusV2 | null>(null)
  const [error, setError] = useState(''), [acting, setActing] = useState(false)
  const [backend, setBackend] = useState<'azure' | 'local'>('azure')
  const [revision, setRevision] = useState(0)
  const actionInFlight = useRef(false)
  useEffect(() => {
    let live = true, timer: number | undefined
    const load = async () => {
      try {
        const next = await dataset.backupStatus()
        if (!live) return
        if (next.schema_version !== 'backup_status_v2') {
          setError('Backup v2 needs the updated backend. Load it at the next safe API deployment; active collection workers can continue.')
          return
        }
        setValue(next); setError('')
        if (next.phase === 'running') timer = window.setTimeout(() => void load(), 2500)
      } catch { if (live) setError('Backup status could not load. Retry without starting another backup.') }
    }
    void load()
    return () => { live = false; window.clearTimeout(timer) }
  }, [revision])
  const action = async (perform: () => Promise<unknown>) => {
    if (actionInFlight.current) return
    actionInFlight.current = true; setActing(true); setError('')
    try { await perform(); setRevision(n => n + 1) } catch { setError('Backup operation could not start. Check connection and operator permissions.') }
    finally { actionInFlight.current = false; setActing(false) }
  }
  const run = value?.latest_run, verified = value?.latest_verified
  const busy = acting || value?.phase === 'running'
  const stage = run?.status === 'UPLOADING' ? 1 : run?.status === 'VERIFYING_REMOTE' ? 2 : ['VERIFYING_RESTORE', 'VERIFIED'].includes(run?.status || '') ? 3 : 0
  const prepared = run?.requires_upload_approval ? run : null
  const plan = prepared?.dry_run
  return <section className="backup-v2" aria-labelledby="backup-heading">
    <header className="backup-heading"><div><span className="pc-eyebrow">DATA PROTECTION</span><h2 id="backup-heading">Backups</h2><p>One portable snapshot for your library, collections and editing knowledge.</p></div><button className="pc-button" disabled={acting} onClick={() => setRevision(n => n + 1)}>Refresh backup status</button></header>
    {error && <p role="alert" className="backup-error">{error}</p>}
    {!value ? !error && <p role="status">Loading backup status…</p> : <>
      <dl className="backup-metrics">
        <div><dt>Latest verified backup</dt><dd>{verified ? date(verified.created_at) : 'Not yet verified'}</dd><small>{verified ? verified.backend === 'azure' ? 'Azure Blob' : 'Local portable export' : 'Create a snapshot and complete its restore check.'}</small></div>
        <div><dt>Snapshot size</dt><dd>{size(run?.snapshot_id ? run.total_bytes : null)}</dd><small>{run?.snapshot_id ? `${run.object_count.toLocaleString()} objects` : run ? 'Measuring snapshot' : 'No snapshot prepared'}</small></div>
        <div><dt>Azure Blob</dt><dd className={value.connection.connected ? 'backup-good' : ''}>{value.connection.connected ? 'Connected ✓' : value.connection.status === 'NOT_CONFIGURED' ? 'Not configured' : 'Connection not verified'}</dd><button className="backup-link" disabled={acting} onClick={() => void action(() => dataset.backupConnection())}>Check connection</button></div>
        <div><dt>Last restore check</dt><dd className={verified?.restore_verified ? 'backup-good' : ''}>{verified?.restore_verified ? 'Verified ✓' : 'Not verified'}</dd><small>{date(verified?.restore_checked_at)}</small></div>
      </dl>
      <div className="backup-actions">
        <fieldset className="backup-destination"><legend>Destination</legend>{(['azure', 'local'] as const).map(option => <label key={option}><input type="radio" name="backup-destination" value={option} checked={backend === option} disabled={busy} onChange={() => setBackend(option)} />{option === 'azure' ? 'Azure Blob backup' : 'Local portable export'}</label>)}</fieldset>
        <button className="pc-button pc-button-primary" disabled={busy || !value.can_create || (backend === 'local' ? !value.local_export_configured : !value.connection.connected)} onClick={() => void action(() => dataset.backup({ action: 'prepare', backend }))}>Create backup</button>
        <button className="pc-button" disabled={busy || !value.can_create || !verified} onClick={() => void action(() => dataset.verifyBackupRestore())}>Verify restore</button>
      </div>
      {!value.can_create && <p className="backup-note">An operator must configure a private destination and enable backup actions. Credentials stay on the server.</p>}
      {backend === 'local' && !value.local_export_configured && <p className="backup-note">Configure the server’s external-disk destination before creating a portable export.</p>}
      {run && <section className="backup-progress" aria-label="Backup progress" aria-live="polite">
        <div className="backup-run-heading"><h3>{prepared ? 'Snapshot ready for approval' : labels[run.status] || 'Backup status'}</h3><span className={`backup-pill status-${run.status}`}>{prepared ? 'Awaiting approval' : labels[run.status] || run.status}</span></div>
        <ol className="backup-stages">{['Snapshot', 'Upload', 'Remote verification', 'Restore test'].map((label, index) => <li key={label} className={run.status === 'VERIFIED' || index < stage ? 'complete' : index === stage ? 'current' : ''} aria-current={index === stage && run.status !== 'VERIFIED' ? 'step' : undefined}>{label}</li>)}</ol>
        {value.phase === 'running' && <progress aria-label="Backup progress" max={run.status === 'UPLOADING' ? Math.max(1, run.object_count) : undefined} value={run.status === 'UPLOADING' ? run.uploaded_objects + run.reused_objects : undefined} />}
        {run.status === 'UPLOADING' && <p>{(run.uploaded_objects + run.reused_objects).toLocaleString()} / {run.object_count.toLocaleString()} objects verified · {size(run.reused_bytes)} reused</p>}
        {plan && <><dl className="backup-plan"><div><dt>Snapshot</dt><dd>{size(plan.total_bytes)}</dd></div><div><dt>New upload</dt><dd>{size(plan.bytes_to_upload)}</dd></div><div><dt>Already stored</dt><dd>{plan.already_remote == null ? 'Unknown' : plan.already_remote.toLocaleString()} objects</dd></div><div><dt>Excluded / pending</dt><dd>{plan.excluded_count} / {plan.pending_count}</dd></div></dl><p className="backup-note">Invalid derived artifacts are declared as exclusions. Canonical evidence must pass validation.</p><button className="pc-button pc-button-primary" disabled={busy || plan.fatal_count > 0 || plan.bytes_to_upload == null} onClick={() => { if (window.confirm(`${prepared?.backend === 'local' ? 'Export' : 'Upload'} ${size(plan.bytes_to_upload)} to the configured ${prepared?.backend === 'local' ? 'local destination' : 'Azure container'}?`)) void action(() => dataset.backup({ action: 'upload', backup_id: prepared?.backup_id })) }}>Start {prepared?.backend === 'local' ? 'export' : 'upload'}</button></>}
        {run.status === 'VERIFIED' && <p className="backup-good">Remote hashes and bounded restore check passed.{run.excluded_count ? ` ${run.excluded_count} declared exclusions remain; this does not recreate missing derived evidence.` : ''}</p>}
        {run.errors.map((item, index) => <p role="alert" className="backup-error" key={index}>{item.message}</p>)}
      </section>}
      <details className="backup-history"><summary>View history <span>{value.history.length} recent runs</span></summary>{!value.history.length ? <p>No backup runs recorded.</p> : <div className="backup-table-wrap"><table><caption className="backup-sr-only">Recent backups</caption><thead><tr><th>Date</th><th>Size</th><th>Uploaded</th><th>Reused</th><th>Status</th><th>Restore</th></tr></thead><tbody>{value.history.map(item => <tr key={item.backup_id}><td>{date(item.created_at)}<small>{item.backend === 'azure' ? 'Azure Blob' : 'Local export'}</small></td><td>{size(item.total_bytes)}</td><td>{size(item.uploaded_bytes)}</td><td>{size(item.reused_bytes)}</td><td>{item.requires_upload_approval ? 'Awaiting approval' : labels[item.status] || item.status}</td><td>{item.restore_verified ? 'Verified' : 'Not verified'}</td></tr>)}</tbody></table></div>}</details>
      <details className="backup-technical"><summary>Technical details</summary><dl><dt>Snapshot</dt><dd>{run?.snapshot_id || 'Not prepared'}</dd><dt>Container</dt><dd>{value.connection.container_display || 'Not configured'}</dd><dt>Previous Dataset backup</dt><dd>{value.legacy.status || 'Not recorded'} — {value.legacy.scope}</dd></dl><p>Restores support full media or metadata with lazy object references. Local export uses the same hash-addressed format.</p></details>
    </>}
  </section>
}
