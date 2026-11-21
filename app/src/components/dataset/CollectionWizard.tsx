import { useEffect, useState } from 'react'
import { dataset } from './client'
import type { BatchDetail, Home } from './types'
import { pretty } from './types'

type Draft = { key: string; file: File | null; title: string; origin: string; platform: string;
  url: string; creator: string; views: string; likes: string; comments: string; shares: string;
  saves: string; followers: string; uploadedAt: string; selected: boolean }
const origins = ['human', 'opus', 'vizard', 'submagic', 'ideogen', 'other', 'unknown']
const platforms = ['youtube_shorts', 'tiktok', 'instagram_reels', 'other']
const numberOrNull = (value: string) => value.trim() === '' ? null : Number(value)
const makeDraft = (file: File | null): Draft => ({ key: crypto.randomUUID(), file,
  title: file?.name.replace(/\.[^.]+$/, '').replaceAll('_', ' ') || '', origin: 'unknown', platform: 'other',
  url: '', creator: '', views: '', likes: '', comments: '', shares: '', saves: '', followers: '',
  uploadedAt: '', selected: false })

function Preview({ file }: { file: File | null }) {
  const [url, setUrl] = useState('')
  useEffect(() => {
    if (!file) return
    const object = URL.createObjectURL(file)
    setUrl(object)
    return () => URL.revokeObjectURL(object)
  }, [file])
  return file ? <video src={url} preload="metadata" muted controls aria-label={file.name} /> : <span>URL reference</span>
}

export default function CollectionWizard({ sources, resume, onClose, onReady }: {
  sources: Home['sources']; resume?: BatchDetail | null;
  onClose: () => void; onReady: (batchId: string, started: boolean) => void;
}) {
  const [step, setStep] = useState(resume ? 2 : 1)
  const [batchId, setBatchId] = useState(resume?.manifest.batch_id || '')
  const [sourceAttached, setSourceAttached] = useState(!!(resume?.manifest.source_sha256 || resume?.source.media?.sha256 || resume?.source.media_url))
  const [name, setName] = useState(resume?.manifest.collection_name || '')
  const [sourceTitle, setSourceTitle] = useState(resume?.source.display_title || '')
  const [creator, setCreator] = useState('')
  const [notes, setNotes] = useState(resume?.manifest.notes || '')
  const [sourceUrl, setSourceUrl] = useState('')
  const [sourceFile, setSourceFile] = useState<File | null>(null)
  const [existingSourceId, setExistingSourceId] = useState('')
  const [drafts, setDrafts] = useState<Draft[]>([])
  const [bulkOrigin, setBulkOrigin] = useState('')
  const [bulkPlatform, setBulkPlatform] = useState('')
  const [generateAsr, setGenerateAsr] = useState(false)
  const [localVisual, setLocalVisual] = useState(false)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [uploadError, setUploadError] = useState('')
  const update = (key: string, change: Partial<Draft>) => setDrafts(rows => rows.map(row => row.key === key ? { ...row, ...change } : row))
  const addFiles = (files: FileList | File[]) => {
    const next = Array.from(files).filter(file => /\.(mp4|mkv|mov|webm|m4v)$/i.test(file.name)).map(makeDraft)
    if (next.length !== files.length) setError('Some files were skipped. Use MP4, MOV, MKV, WebM, or M4V.')
    setDrafts(rows => [...rows, ...next])
  }
  const nextSource = async () => {
    setError('')
    if (!name.trim() || !sourceTitle.trim()) { setError('Collection name and source title are required.'); return }
    if (!existingSourceId && !sourceFile && !sourceUrl.trim()) { setError('Choose a local source file, an existing source, or a URL reference.'); return }
    try {
      let id = batchId
      if (!id) {
        setBusy('Creating collection…')
        const result = await dataset.create({ collection_name: name.trim(), source_title: sourceTitle.trim(),
          creator_name: creator.trim() || null, notes: notes.trim() || null,
          source_url: sourceUrl.trim() || null, existing_source_id: existingSourceId || null })
        id = result.batch_id; setBatchId(id)
        if (existingSourceId) setSourceAttached(true)
      }
      if (sourceFile && !sourceAttached) {
        setBusy('Uploading source video…')
        await dataset.uploadSource(id, sourceFile)
        setSourceAttached(true)
      }
      setStep(2)
    } catch (cause) { setError(String(cause)) } finally { setBusy('') }
  }
  const applyBulk = () => setDrafts(rows => rows.map(row => row.selected ? {
    ...row, ...(bulkOrigin ? { origin: bulkOrigin } : {}), ...(bulkPlatform ? { platform: bulkPlatform } : {}),
  } : row))
  const submit = async () => {
    setBusy('Uploading shorts…'); setError(''); setUploadError('')
    try {
      const files: File[] = []
      const items = drafts.map(row => {
        const file_index = row.file ? files.push(row.file) - 1 : null
        return { file_index, title: row.title.trim() || row.file?.name || 'Untitled short',
          origin: row.origin === 'other' ? 'unknown' : row.origin,
          origin_detail: row.origin === 'other' ? 'Other' : null,
          platform: row.platform, url: row.url.trim() || null,
          creator: { ...(row.creator.trim() ? { name: row.creator.trim() } : {}),
                     ...(row.followers ? { followers: numberOrNull(row.followers) } : {}) },
          views: numberOrNull(row.views), likes: numberOrNull(row.likes), comments: numberOrNull(row.comments),
          shares: numberOrNull(row.shares), saves: numberOrNull(row.saves), uploaded_at: row.uploadedAt || null }
      })
      if (items.length) {
        const uploaded = await dataset.uploadShorts(batchId, items, files)
        const failed = uploaded.items.flatMap((item, index) => item.status === 'failed' ? [drafts[index]] : [])
        setDrafts(failed)
        if (failed.length) {
          setUploadError(uploaded.items.filter(item => item.status === 'failed').map(item => item.error).join(' · '))
          setStep(2)
          return
        }
      }
      const saved = await dataset.batch(batchId)
      const hasSource = !!(saved.manifest.source_sha256 || saved.source.media?.sha256)
      const hasLocalShort = saved.manifest.shorts.some(item => !!item.media)
      if (!hasSource || !hasLocalShort) {
        onReady(batchId, false)
        return
      }
      setBusy('Starting collection analysis…')
      await dataset.startBuild(batchId, { generate_asr: generateAsr, local_visual: localVisual, vocal_isolation: false })
      onReady(batchId, true)
    } catch (cause) { setError(String(cause)) } finally { setBusy('') }
  }
  const originsCount = drafts.reduce<Record<string, number>>((acc, row) => {
    acc[row.origin] = (acc[row.origin] || 0) + 1; return acc
  }, {})
  const bytes = (sourceFile?.size || 0) + drafts.reduce((sum, row) => sum + (row.file?.size || 0), 0)
  const performanceCount = drafts.filter(row => [row.views, row.likes, row.comments, row.shares, row.saves].some(Boolean)).length

  return <div className="dw-modal-backdrop" role="presentation"><div className="dw-wizard" role="dialog" aria-modal="true" aria-label="New dataset collection">
    <div className="dw-wizard-head"><div><small>DATASET COLLECTION</small><h2>{resume ? 'Add to collection' : 'New collection'}</h2></div><button className="dw-icon-btn" onClick={onClose} aria-label="Close wizard">×</button></div>
    <div className="dw-steps">{['Source', 'Shorts', 'Review'].map((label, index) => <span key={label} className={step === index + 1 ? 'active' : step > index + 1 ? 'done' : ''}>{index + 1}. {label}</span>)}</div>
    {error && <div className="dw-error" role="alert">{error}</div>}{uploadError && <div className="dw-error" role="alert">{uploadError}</div>}
    <div className="dw-wizard-body">
      {step === 1 && <div className="dw-field-grid">
        <label>Collection name<input value={name} onChange={event => setName(event.target.value)} placeholder="Creator interview — October" maxLength={160} /></label>
        <label>Source title<input value={sourceTitle} onChange={event => setSourceTitle(event.target.value)} placeholder="How the project began" maxLength={160} /></label>
        <label>Creator (optional)<input value={creator} onChange={event => setCreator(event.target.value)} placeholder="Creator name" /></label>
        <label>Existing dataset source<select value={existingSourceId} onChange={event => { setExistingSourceId(event.target.value); if (event.target.value) setSourceFile(null) }}><option value="">Upload a new source</option>{sources.map(source => <option key={source.source_id} value={source.source_id}>{source.display_title} · {source.source_id.slice(0, 16)}</option>)}</select></label>
        {!existingSourceId && <label className="dw-full">Local source video<input type="file" accept="video/*,.mkv,.m4v" onChange={event => setSourceFile(event.target.files?.[0] || null)} />{sourceFile && <small>{sourceFile.name} · {(sourceFile.size / 1024 / 1024).toFixed(1)} MB</small>}</label>}
        <label className="dw-full">Source URL (reference only)<input value={sourceUrl} onChange={event => setSourceUrl(event.target.value)} placeholder="https://…" type="url" /><small>URL downloading is not available. Analysis needs local media or an existing source.</small></label>
        <label className="dw-full">Notes (optional)<textarea value={notes} onChange={event => setNotes(event.target.value)} rows={2} /></label>
      </div>}
      {step === 2 && <>
        <div className="dw-drop" onDragOver={event => event.preventDefault()} onDrop={event => { event.preventDefault(); addFiles(event.dataTransfer.files) }}>
          <strong>Drop short videos here</strong><span>or choose files — any count, MP4/MOV/MKV/WebM</span><input aria-label="Choose short videos" type="file" accept="video/*,.mkv,.m4v" multiple onChange={event => { if (event.target.files) addFiles(event.target.files); event.target.value = '' }} />
          <button type="button" onClick={() => setDrafts(rows => [...rows, makeDraft(null)])}>+ Add URL-only reference</button>
        </div>
        {drafts.length > 0 && <div className="dw-bulk"><span>{drafts.filter(row => row.selected).length} selected</span><button type="button" onClick={() => setDrafts(rows => rows.map(row => ({ ...row, selected: true })))}>Select all</button><select aria-label="Bulk origin" value={bulkOrigin} onChange={event => setBulkOrigin(event.target.value)}><option value="">Set origin…</option>{origins.map(o => <option key={o} value={o}>{pretty(o)}</option>)}</select><select aria-label="Bulk platform" value={bulkPlatform} onChange={event => setBulkPlatform(event.target.value)}><option value="">Set platform…</option>{platforms.map(p => <option key={p} value={p}>{pretty(p)}</option>)}</select><button type="button" onClick={applyBulk}>Apply</button></div>}
        <div className="dw-drafts">{drafts.map((row, index) => <div className="dw-draft" key={row.key}>
          <div className="dw-draft-preview"><Preview file={row.file} /></div><div className="dw-draft-fields"><div className="dw-draft-top"><label><input type="checkbox" checked={row.selected} onChange={event => update(row.key, { selected: event.target.checked })} /> Short {index + 1}</label><button type="button" onClick={() => setDrafts(rows => rows.filter(item => item.key !== row.key))}>Remove</button></div>
            <input aria-label={`Short ${index + 1} title`} value={row.title} placeholder="Short title" onChange={event => update(row.key, { title: event.target.value })} />
            <div className="dw-inline"><label>Origin<select value={row.origin} onChange={event => update(row.key, { origin: event.target.value })}>{origins.map(o => <option key={o} value={o}>{pretty(o)}</option>)}</select></label><label>Platform<select value={row.platform} onChange={event => update(row.key, { platform: event.target.value })}>{platforms.map(p => <option key={p} value={p}>{pretty(p)}</option>)}</select></label></div>
            <details><summary>URL, creator & performance · optional</summary><div className="dw-optional"><label>Original URL<input value={row.url} onChange={event => update(row.key, { url: event.target.value })} /></label><label>Creator<input value={row.creator} onChange={event => update(row.key, { creator: event.target.value })} /></label>{(['views', 'likes', 'comments', 'shares', 'saves', 'followers'] as const).map(key => <label key={key}>{pretty(key)}<input type="number" min="0" value={row[key]} onChange={event => update(row.key, { [key]: event.target.value })} /></label>)}<label>Upload date<input type="date" value={row.uploadedAt} onChange={event => update(row.key, { uploadedAt: event.target.value })} /></label></div></details>
          </div></div>)}{!drafts.length && <p className="dw-empty">No shorts added yet. Add files or a URL reference.</p>}</div>
      </>}
      {step === 3 && <div className="dw-review-batch"><div className="dw-review-metrics"><div><small>SOURCE</small><b>{sourceTitle || 'Existing source'}</b><span>{sourceAttached ? 'Local media ready' : 'Reference only · analysis unavailable'}</span></div><div><small>SHORTS</small><b>{drafts.length + (resume?.shorts.length || 0)}</b><span>{drafts.filter(row => !!row.file).length} new local files</span></div><div><small>PERFORMANCE</small><b>{performanceCount}/{drafts.length}</b><span>new shorts with raw metrics</span></div><div><small>LOCAL UPLOAD</small><b>{(bytes / 1024 / 1024).toFixed(1)} MB</b><span>approximate browser files</span></div></div><p>Origins: {Object.entries(originsCount).map(([origin, count]) => `${pretty(origin)} ${count}`).join(' · ') || 'none selected'}</p>
        <div className="dw-options"><label><input type="checkbox" checked={generateAsr} onChange={event => setGenerateAsr(event.target.checked)} /> Generate speech transcript with installed IDEOGEN ASR when cache is missing</label><label><input type="checkbox" checked={localVisual} onChange={event => setLocalVisual(event.target.checked)} /> Run optional local visual matching</label><small>Analysis can complete with partial evidence. Unsupported visual, SFX, or story signals remain unknown.</small></div>
      </div>}
    </div>
    <div className="dw-wizard-foot"><button type="button" className="dw-secondary" disabled={!!busy || step === 1 || !!resume && step === 2} onClick={() => setStep(step - 1)}>Back</button><span>{busy || ''}</span>{step === 1 ? <button className="dw-primary" disabled={!!busy} onClick={() => void nextSource()}>Continue to shorts</button> : step === 2 ? <button className="dw-primary" disabled={!!busy || (!drafts.length && !resume?.shorts.length)} onClick={() => setStep(3)}>Review collection</button> : <button className="dw-primary" disabled={!!busy} onClick={() => void submit()}>{sourceAttached ? 'Analyze collection' : 'Save reference collection'}</button>}</div>
  </div></div>
}
