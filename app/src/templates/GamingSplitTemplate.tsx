import { useEffect, useRef, useState } from 'react'
import type { FormEvent, PointerEvent } from 'react'
import { api } from '../api'
import { DEFAULT_CAPTION_PRESET } from '../creativePresets'
import type { GenerationConfig, VideoRegion } from '../types'
import './gaming-split-template.css'

const regionFields = ['Left', 'Top', 'Width', 'Height'] as const
const emptyRegion = ['', '', '', '']

function youtubeVideoId(link: string) {
  try {
    const parsed = new URL(link)
    if (parsed.hostname === 'youtu.be') return parsed.pathname.split('/')[1] || null
    if (!['www.youtube.com', 'youtube.com', 'm.youtube.com'].includes(parsed.hostname)) return null
    if (parsed.pathname === '/watch') return parsed.searchParams.get('v')
    const [, kind, id] = parsed.pathname.split('/')
    return ['live', 'shorts', 'embed'].includes(kind) ? id || null : null
  } catch {
    return null
  }
}

function rectangle(values: string[]): VideoRegion | null {
  const [left, top, width, height] = values.map(Number)
  if (values.some((value) => !value.trim()) || ![left, top, width, height].every(Number.isFinite)) return null
  if (left < 0 || top < 0 || width <= 0 || height <= 0 || left + width > 100 || top + height > 100) return null
  if (width === 100 && height === 100) return null
  return [left / 100, top / 100, width / 100, height / 100]
}

function point(event: PointerEvent<HTMLDivElement>) {
  const bounds = event.currentTarget.getBoundingClientRect()
  return [
    Math.round(1000 * Math.max(0, Math.min(1, (event.clientX - bounds.left) / bounds.width))) / 10,
    Math.round(1000 * Math.max(0, Math.min(1, (event.clientY - bounds.top) / bounds.height))) / 10,
  ]
}

interface Props {
  onBrowse: () => void
  onOpenProject: (id: string) => Promise<void>
}

export function GamingSplitTemplate({ onBrowse, onOpenProject }: Props) {
  const [url, setUrl] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState('')
  const [previewMessage, setPreviewMessage] = useState('')
  const [loadingPreview, setLoadingPreview] = useState(false)
  const [frameRatio, setFrameRatio] = useState<number | null>(null)
  const [drawing, setDrawing] = useState(false)
  const [region, setRegion] = useState(emptyRegion)
  const [topShare, setTopShare] = useState(40)
  const [gameplayView, setGameplayView] = useState<'center' | 'full' | 'crop'>('center')
  const [adaptiveFit, setAdaptiveFit] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [createdJob, setCreatedJob] = useState('')
  const dragStart = useRef<number[] | null>(null)
  const videoRef = useRef<HTMLVideoElement>(null)
  const previewRequest = useRef(0)
  const submitting = useRef(false)
  const facecam = rectangle(region)

  useEffect(() => {
    if (!file) return
    const objectUrl = URL.createObjectURL(file)
    setPreviewUrl(objectUrl)
    return () => URL.revokeObjectURL(objectUrl)
  }, [file])

  function resetPreview() {
    previewRequest.current += 1
    setLoadingPreview(false)
    setPreviewMessage('')
    setPreviewUrl('')
    setFrameRatio(null)
    setDrawing(false)
    setRegion(emptyRegion)
  }

  async function loadProjectSource() {
    const request = ++previewRequest.current
    setLoadingPreview(true)
    setPreviewMessage('')
    try {
      const link = url.trim()
      const videoId = youtubeVideoId(link)
      const project = (await api.listJobs()).find((job) => job.ingested && job.source &&
        (job.source === link || (videoId && youtubeVideoId(job.source) === videoId)))
      const result = project && await api.jobResults(project.id)
      if (request !== previewRequest.current) return
      const media = result?.ingest?.media_path
      if (!media || !result) {
        setPreviewMessage('No local copy found in Projects. Enter the panel bounds below or choose a local recording.')
        return
      }
      setPreviewUrl(api.fileUrl(media.startsWith('/') ? media : result.dir + '/' + media))
    } catch {
      if (request === previewRequest.current) setPreviewMessage('Could not load the project source. You can enter the panel bounds below.')
    } finally {
      if (request === previewRequest.current) setLoadingPreview(false)
    }
  }

  async function createProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting.current || createdJob) return
    if (!file && !/^https?:\/\/\S+$/i.test(url.trim())) {
      setError('Enter a video link starting with https:// or choose a local recording.')
      return
    }
    if (!facecam) {
      setError('Select the full facecam panel inside the source frame and leave space for gameplay.')
      return
    }
    submitting.current = true
    setBusy(true)
    setError('')
    const config: GenerationConfig = {
      layout: { gaming_split: { mode: 'facecam_game', facecam, top_share: topShare / 100, gameplay_view: gameplayView, adaptive_fit: gameplayView === 'crop' && adaptiveFit } },
      captions: { preset_id: DEFAULT_CAPTION_PRESET },
    }
    try {
      const job = file
        ? await api.uploadVideo(file, 'ollama', '', DEFAULT_CAPTION_PRESET, '', config)
        : await api.runJob(url.trim(), '', '', '', '', undefined, config)
      setCreatedJob(job.job_id)
      await onOpenProject(job.job_id)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not open the gaming project.')
    } finally {
      submitting.current = false
      setBusy(false)
    }
  }

  function updateRegion(event: PointerEvent<HTMLDivElement>) {
    if (!dragStart.current) return
    const [x, y] = dragStart.current
    const [endX, endY] = point(event)
    setRegion([Math.min(x, endX), Math.min(y, endY), Math.abs(x - endX), Math.abs(y - endY)].map((value) => String(Math.round(value * 10) / 10)))
  }

  return (
    <div className="media-gallery-theme gaming-template">
      <header className="gaming-template-header">
        <button type="button" className="btn-secondary" onClick={onBrowse}>← Templates</button>
      </header>
      <main>
        <h1>Facecam + gameplay</h1>
        <p>Make a vertical clip with the streamer above the gameplay.</p>
        <div className="gaming-template-grid">
          <form onSubmit={createProject}>
            <fieldset disabled={busy || Boolean(createdJob)}>
              <legend>Source and facecam</legend>
              <label htmlFor="gaming-link">Video link</label>
              <input id="gaming-link" type="url" placeholder="Paste your stream link" value={url} disabled={Boolean(file)} onChange={(event) => {
                resetPreview()
                setUrl(event.target.value)
              }} />
              {url.trim() && !file && (
                <button type="button" className="btn-secondary" disabled={loadingPreview} onClick={() => void loadProjectSource()}>
                  {loadingPreview ? 'Looking for source…' : 'Preview from Projects'}
                </button>
              )}
              <label htmlFor="gaming-video">Or choose a local recording</label>
              <input id="gaming-video" type="file" accept="video/*,.mkv" onChange={(event) => {
                setFile(event.target.files?.[0] ?? null)
                resetPreview()
              }} />
              <h2>Facecam region</h2>
              <p>Draw a box around the full facecam. You can also enter its bounds as percentages of the source.</p>
              {previewMessage && <p role="status">{previewMessage}</p>}
              {previewUrl && (
                <>
                  {frameRatio && (
                    <button type="button" className="btn-secondary" aria-pressed={drawing} onClick={() => setDrawing(!drawing)}>
                      {drawing ? 'Finish selecting' : 'Draw facecam box'}
                    </button>
                  )}
                  <div className="gaming-picker" style={{ aspectRatio: frameRatio ?? undefined }}>
                    <video ref={videoRef} aria-label="Source recording" src={previewUrl} controls={!drawing} playsInline preload="metadata"
                      onError={() => setPreviewMessage('This video cannot play in the browser. You can still enter the panel bounds manually.')}
                      onLoadedMetadata={(event) => {
                        const { videoWidth, videoHeight } = event.currentTarget
                        if (videoWidth && videoHeight) setFrameRatio(videoWidth / videoHeight)
                      }}
                    />
                    {drawing && (
                      <div className="gaming-picker-overlay" aria-hidden="true"
                        onPointerDown={(event) => {
                          if (event.button !== 0 || !event.isPrimary) return
                          videoRef.current?.pause()
                          dragStart.current = point(event)
                          event.currentTarget.setPointerCapture(event.pointerId)
                        }}
                        onPointerMove={updateRegion}
                        onPointerUp={(event) => { updateRegion(event); dragStart.current = null }}
                        onPointerCancel={() => { dragStart.current = null }}
                      >
                        {facecam && <span style={{ left: region[0] + '%', top: region[1] + '%', width: region[2] + '%', height: region[3] + '%' }} />}
                      </div>
                    )}
                  </div>
                </>
              )}
              <div className="gaming-region-fields">
                {regionFields.map((field, index) => (
                  <label key={field}>{field} %
                    <input type="number" min="0" max="100" step="0.1" required value={region[index]} onChange={(event) =>
                      setRegion(region.map((value, i) => i === index ? event.target.value : value))
                    } />
                  </label>
                ))}
              </div>
              <details className="gaming-settings">
                <summary>Adjust split and framing</summary>
                <div>
                  <label htmlFor="gaming-share">{gameplayView === 'crop' && adaptiveFit ? 'Minimum facecam height' : 'Facecam height'} · {topShare}%</label>
                  <input id="gaming-share" type="range" min="20" max="60" value={topShare} onChange={(event) => setTopShare(Number(event.target.value))} />
                  <label htmlFor="gaming-view">Gameplay framing</label>
                  <select id="gaming-view" value={gameplayView} onChange={({ target: { value } }) => setGameplayView(value === 'crop' || value === 'full' ? value : 'center')}>
                    <option value="center">Centered action · fill pane</option>
                    <option value="crop">Avoid original facecam · fill pane</option>
                    <option value="full">Wide view with padding</option>
                  </select>
                  {gameplayView === 'crop' && <label className="gaming-fit-toggle">
                    <input type="checkbox" checked={adaptiveFit} onChange={(event) => setAdaptiveFit(event.target.checked)} />
                    Adjust facecam size to fit the gameplay
                  </label>}
                </div>
              </details>
              <button type="submit" className="btn-primary">{busy ? 'Creating project…' : 'Create gaming project'}</button>
            </fieldset>
            {error && <p role="alert">{error}</p>}
            {createdJob && <a href={`#project/${encodeURIComponent(createdJob)}/lifecycle`}>Open project</a>}
          </form>
          <aside aria-label="Output layout">
            <h2>Output layout</h2>
            <div className="gaming-output-layout">
              <div style={{ flexBasis: topShare + '%' }}>Facecam · {topShare}%</div>
              <div>Gameplay · {100 - topShare}%</div>
            </div>
            <p>{gameplayView === 'center' ? 'The center of the game fills the lower pane. The original camera may appear in this crop.' : gameplayView === 'crop' ? 'The lower pane fills edge to edge using gameplay outside the camera area.' : 'The wide view uses padding and masks the original camera area.'} The headline appears on the cover image.</p>
          </aside>
        </div>
      </main>
    </div>
  )
}
