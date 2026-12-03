import { redesignedUI, safeUserMessage } from '../design-system/redesign'
import CaptionPresetPreview from './CaptionPresetPreview'
import { CAPTION_PRESETS, DEFAULT_CAPTION_PRESET, cleanCaptionColor, captionPresetForConfig } from '../creativePresets'
import { useCallback, useEffect, useMemo, useRef, useState, type MouseEvent as ReactMouseEvent } from 'react'
import { api, ClipEditConflict, listen } from '../api'
import { isDemoMode } from '../demo/transport'
import './EditorWorkspace.css'
import { createEditorSaveQueue, trackClipEditWrite, waitForClipEditWrites } from './editorSaveQueue'
import CaptionCorrectionPanel from './CaptionCorrectionPanel'
import { type CaptionCorrection, correctedCaption } from './captionCorrections'
import { projectSourceTime, sourceAtOutputTime } from '../design-system/editEvidence'

/**
 * The per-clip timeline editor. One horizontal timeline over a ±45s context
 * window: waveform, word blocks, event badges, free-drag bounds handles,
 * click-to-toggle dead-space cuts, and an overlay track with drag/resize/
 * delete + opt-in animation per item. RE-RENDER CLIP applies everything.
 */

interface Word { word: string; start: number; end: number; speaker?: number }
type SourceRange = [number, number]
interface Cut {
  start: number; end: number; kept: boolean; reason: string
  active: boolean; kept_pause_indexes: number[]
}
interface PausePreview { cuts: Cut[]; ranges: SourceRange[] }
interface OverlayItem {
  id: string; query: string; source: string; image_path: string
  start: number; end: number; x: number; y: number; scale: number
  animation: string; phrase: string
}
type OverlayEdge = 'l' | 'r'
type TimelineDrag = { kind: 'bound-l' | 'bound-r' | 'scrub' }
  | { kind: 'overlay'; id: string; anchor: number; edge?: OverlayEdge }
interface EditState {
  start: number; end: number
  caption_preset: string | null; camera_mode: string | null
  remove_dead_space: boolean; disabled_cuts: number[]
  kept_pauses?: SourceRange[] | null
  overlays: OverlayItem[]
  caption_corrections?: CaptionCorrection[]
  cut_policy?: 'inherit'|'manual'
  retained_ranges?: SourceRange[] | null
}
interface FramingTrajectory {
  fps: number; frames: number[][]; source_start: number; source_end: number
  clock?: 'source' | 'output'
}
interface CaptionPosition { x: number; y: number }
interface PreviewCaptionCue {
  start: number; end: number; words: string[]; active: number | null
  position?: CaptionPosition
}
interface CaptionPreview {
  style: {
    font?: string; size?: number; font_weight?: number; position?: CaptionPosition
    alignment?: 'left' | 'center' | 'right'; preset_id?: string
    base_color?: string; active_color?: string; stroke_width?: number; stroke_color?: string
    shadow?: number; shadow_color?: string; uppercase?: boolean
  } | null
  cues: PreviewCaptionCue[]
}
interface EditContext {
  ok: boolean
  window: { start: number; end: number }
  media_path: string
  media_url?: string | null
  probe: { width: number; height: number }
  trajectory: FramingTrajectory | null
  published_framing?: FramingTrajectory | null
  run_camera_mode?: string
  edit: EditState
  edit_revision?: string
  words: Word[]
  rms: number[]
  rms_grid: number
  events: { type: string; start: number; end: number }[]
  pause_preview: PausePreview
  run_caption_preset: string
  caption_correction_audit?: { unapplied?: CaptionCorrection[] }
  caption_style?: {
    font: string; size: number; position: { y: number }; display_mode: string; words_per_phrase: number
    base_color: string; active_color: string; stroke_width: number; stroke_color: string
    shadow: number; shadow_color: string; uppercase: boolean
  }
}

const PRESETS = CAPTION_PRESETS.map(preset => preset.id)
const CAMERAS = ['cut', 'pan', 'locked']
const ANIMS = ['none', 'pop', 'ping']

function overlayTiming(overlay: OverlayItem, delta: number, duration: number, edge?: OverlayEdge) {
  if (delta === 0) return { start: overlay.start, end: overlay.end }
  const end = Math.min(duration, overlay.end)
  const length = end - overlay.start
  const minimum = Math.min(.4, length)
  if (edge === 'l') return { start: Math.max(0, Math.min(end - minimum, overlay.start + delta)), end }
  if (edge === 'r') return { start: overlay.start, end: Math.max(overlay.start + minimum, Math.min(duration, end + delta)) }
  const start = Math.max(0, Math.min(duration - length, overlay.start + delta))
  return { start, end: start + length }
}

function fmt(t: number): string {
  const m = Math.floor(t / 60)
  const s = (t % 60).toFixed(1)
  return `${m}:${s.padStart(4, '0')}`
}

function pausePreviewKey(edit: EditState | null | undefined): string {
  if (!edit) return ''
  const { start, end, cut_policy, remove_dead_space } = edit
  return JSON.stringify({
    start, end, cut_policy: cut_policy ?? 'manual', remove_dead_space,
    retained_ranges: edit.retained_ranges ?? null,
    kept_pauses: edit.kept_pauses ?? null, disabled_cuts: edit.disabled_cuts,
  })
}

interface Props {
  jobId: string
  clipIndex: number
  onClose: () => void
  onRendered: () => void
}

export default function ClipEditor({ jobId, clipIndex, onClose, onRendered }: Props) {
  const [ctx, setCtx] = useState<EditContext | null>(null)
  const [edit, setEdit] = useState<EditState | null>(null)
  const [past, setPast] = useState<EditState[]>([])
  const [future, setFuture] = useState<EditState[]>([])
  const [reviewChanges, setReviewChanges] = useState(false)
  const [savedEdit, setSavedEdit] = useState<EditState | null>(null)
  const [rendering, setRendering] = useState(false)
  const [renderMsg, setRenderMsg] = useState('')
  const [suggesting, setSuggesting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [selectedOverlay, setSelectedOverlay] = useState<string | null>(null)
  const [settingsTab, setSettingsTab] = useState<'captions' | 'framing'>('captions')
  const [saveStatus,setSaveStatus]=useState<'saved'|'saving'|'error'|'conflict'>('saved')
  const [saveError,setSaveError]=useState('')
  const saveMounted=useRef(true)
  const editorIdentity=`${jobId}:${clipIndex}`
  const activeIdentity=useRef(editorIdentity)
  activeIdentity.current=editorIdentity
  const loadRequest=useRef(0)
  const editRevision = useRef<string | undefined>(undefined)
  const saveQueue=useMemo(()=>createEditorSaveQueue<EditState>(
    async value => {
      const result = await api.saveClipEdits(jobId, { [String(clipIndex)]: value }, editRevision.current)
      editRevision.current = result.edit_revision ?? editRevision.current
    },
    value=>{if(saveMounted.current && activeIdentity.current===editorIdentity){setSavedEdit(value);setSaveStatus('saved');setSaveError('')}},
    error => {
      if (!saveMounted.current || activeIdentity.current !== editorIdentity) return
      setSaveStatus(error instanceof ClipEditConflict ? 'conflict' : 'error')
      setSaveError(safeUserMessage(error instanceof Error ? error.message : null, 'Could not save changes. Retry before leaving.'))
    },
    editorIdentity,
  ),[jobId,clipIndex,editorIdentity])
  useEffect(()=>{saveMounted.current=true;return()=>{saveMounted.current=false}},[])
  const railRef = useRef<HTMLDivElement>(null)
  const overlayRailRef = useRef<HTMLDivElement>(null)
  const overlayPlayheadRef = useRef<HTMLDivElement>(null)
  const [draggingBounds, setDraggingBounds] = useState(false)
  const dragBaseline = useRef<EditState | null>(null)
  const dragRef = useRef<TimelineDrag | null>(null)
  const monitorDragRef = useRef<{ id: string; el: HTMLImageElement } | null>(null)

  // --- source-monitor player state ---------------------------------------
  const videoRef = useRef<HTMLVideoElement>(null)
  const stageRef = useRef<HTMLDivElement>(null)        // the 9:16 output frame
  const playheadRef = useRef<HTMLDivElement>(null)     // moved via rAF, no re-render
  const [playing, setPlaying] = useState(false)
  const [timeLabel, setTimeLabel] = useState('')
  const [visibleOverlays, setVisibleOverlays] = useState<string[]>([])
  const visibleOverlaysRef = useRef<string[]>([])
  const editRef = useRef<EditState | null>(null)       // rAF reads latest edit
  editRef.current = edit
  const [pauseResponse, setPauseResponse] = useState<{ key: string; preview: PausePreview | null } | null>(null)
  const [pauseRetry, setPauseRetry] = useState(0)
  const pauseKey = pausePreviewKey(edit)
  const inherited = edit?.cut_policy === 'inherit' && !!edit.retained_ranges?.length
  const initialPreview = pauseKey === pausePreviewKey(ctx?.edit) ? ctx?.pause_preview : undefined
  const needsPreview = !initialPreview && (!!edit?.remove_dead_space || inherited)
  const responseKey = JSON.stringify([editorIdentity, pauseKey])
  const currentResponse = pauseResponse?.key === responseKey ? pauseResponse : null
  let pausePreview: PausePreview | null = initialPreview ?? null
  if (needsPreview) pausePreview = currentResponse?.preview ?? null
  else if (!pausePreview && edit) pausePreview = { ranges: [[edit.start, edit.end]], cuts: [] }
  const pausePreviewRef = useRef(pausePreview)
  pausePreviewRef.current = pausePreview
  const outputDuration = pausePreview?.ranges.reduce((elapsed, [a, b]) => elapsed + (b - a), 0) ?? 0
  const outputDurationRef = useRef(outputDuration)
  outputDurationRef.current = outputDuration
  const seekPending = useRef<number | null>(null)
  const [framingResponse, setFramingResponse] = useState<{ key: string; trajectory: FramingTrajectory | null } | null>(null)
  const [framingRetry, setFramingRetry] = useState(0)
  const framingDraft = edit ? JSON.stringify({ start: edit.start, end: edit.end, camera_mode: edit.camera_mode }) : ''
  const framingKey = JSON.stringify([editorIdentity, framingDraft])
  const currentFraming = framingResponse?.key === framingKey ? framingResponse : null
  const sameFramingBounds = edit && ctx && edit.start === ctx.edit.start && edit.end === ctx.edit.end
  const savedFraming = sameFramingBounds && edit.camera_mode === ctx.edit.camera_mode &&
    pauseKey === pausePreviewKey(ctx.edit) ? ctx.published_framing : null
  const sourceFraming = sameFramingBounds && !edit.camera_mode &&
    edit.start === ctx.trajectory?.source_start && edit.end === ctx.trajectory.source_end ? ctx.trajectory : null
  const needsFraming = !!(ctx && edit && !savedFraming && !sourceFraming)
  const framingRef = useRef<FramingTrajectory | null>(null)
  framingRef.current = savedFraming ?? sourceFraming ?? currentFraming?.trajectory ?? null
  const [captionResponse, setCaptionResponse] = useState<{ key: string; preview: CaptionPreview | null } | null>(null)
  const [captionRetry, setCaptionRetry] = useState(0)
  const [activeCaption, setActiveCaption] = useState<PreviewCaptionCue | null>(null)
  const activeCaptionRef = useRef<PreviewCaptionCue | null>(null)
  const captionDraft = edit ? JSON.stringify({
    ...JSON.parse(pauseKey), clip: clipIndex, caption_preset: edit.caption_preset,
    caption_corrections: edit.caption_corrections ?? [],
  }) : ''
  const captionKey = JSON.stringify([editorIdentity, captionDraft])
  const currentCaptions = captionResponse?.key === captionKey ? captionResponse : null
  const captionPreviewRef = useRef<CaptionPreview | null>(null)
  captionPreviewRef.current = currentCaptions?.preview ?? null

  useEffect(() => {
    if (!captionDraft || draggingBounds) return
    let cancelled = false
    const timer = window.setTimeout(() => {
      api.editTool<CaptionPreview>(jobId, 'caption-preview', JSON.parse(captionDraft))
        .then(preview => { if (!cancelled) setCaptionResponse({ key: captionKey, preview: Array.isArray(preview?.cues) ? preview : null }) })
        .catch(() => { if (!cancelled) setCaptionResponse({ key: captionKey, preview: null }) })
    }, 180)
    return () => { cancelled = true; window.clearTimeout(timer) }
  }, [jobId, captionDraft, captionKey, captionRetry, draggingBounds])

  useEffect(() => {
    if (!needsFraming || draggingBounds) return
    let cancelled = false
    const timer = window.setTimeout(() => {
      api.editTool<{ trajectory: FramingTrajectory }>(jobId, 'framing-preview', JSON.parse(framingDraft))
        .then(response => {
          if (!cancelled) setFramingResponse({ key: framingKey, trajectory: response.trajectory })
        })
        .catch(() => {
          if (!cancelled) setFramingResponse({ key: framingKey, trajectory: null })
        })
    }, 180)
    return () => { cancelled = true; window.clearTimeout(timer) }
  }, [jobId, needsFraming, framingKey, framingDraft, framingRetry, draggingBounds])

  useEffect(() => {
    if (!needsPreview || draggingBounds) return
    let cancelled = false
    const timer = window.setTimeout(() => {
      api.editTool<PausePreview>(jobId, 'pause-preview', JSON.parse(pauseKey))
        .then(preview => { if (!cancelled) setPauseResponse({ key: responseKey, preview }) })
        .catch(() => { if (!cancelled) setPauseResponse({ key: responseKey, preview: null }) })
    }, 180)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [jobId, pauseKey, responseKey, needsPreview, pauseRetry, draggingBounds])

  const reload = useCallback(() => {
    const version=++loadRequest.current
    void (async () => {
      try {
        await waitForClipEditWrites(editorIdentity)
        if (version !== loadRequest.current) return
        const context = await api.editTool<EditContext>(jobId, 'context', { clip: clipIndex })
        if (version !== loadRequest.current) return
        editRevision.current = context.edit_revision
        setCtx(context)
        setEdit(context.edit)
        setSavedEdit(context.edit)
        setPast([])
        setFuture([])
        setReviewChanges(false)
        setSaveStatus('saved')
        setSaveError('')
        setError(null)
      } catch (error) {
        if (version === loadRequest.current) setError(String(error))
      }
    })()
  }, [jobId, clipIndex, editorIdentity])

  useEffect(()=>{reload();return()=>{++loadRequest.current}}, [reload])
  useEffect(()=>{
    const protectDraft=(event:BeforeUnloadEvent)=>{
      if(edit && savedEdit && JSON.stringify(edit)!==JSON.stringify(savedEdit)) {
        event.preventDefault();event.returnValue=''
      }
    }
    window.addEventListener('beforeunload',protectDraft)
    return()=>window.removeEventListener('beforeunload',protectDraft)
  },[edit,savedEdit])

  useEffect(() => {
    let un: (() => void) | null = null
    let disposed = false
    listen<{ event: string; job_id?: string; clip_index?: number; message?: string; ok?: boolean; error?: string }>(
      'pipeline-event',
      ({ payload }) => {
        if (payload.job_id !== jobId || payload.clip_index !== clipIndex) return
        if (payload.event === 'progress') setRenderMsg(payload.message ?? '')
        if (payload.event === 'result') {
          setRendering(false)
          if (payload.ok) {
            setRenderMsg('done ✓')
            onRendered()
          } else setError(String(payload.error))
        }
      }
    ).then((u) => { if (disposed) u(); else un = u })
    return () => { disposed = true; un?.() }
  }, [onRendered, jobId, clipIndex])

  const win = ctx?.window
  const span = win ? win.end - win.start : 1
  const toPx = useCallback(
    (t: number) => (win ? ((t - win.start) / span) * 100 : 0),
    [win, span]
  )
  const fromClientX = useCallback(
    (clientX: number): number => {
      const rail = railRef.current
      if (!rail || !win) return 0
      const rect = rail.getBoundingClientRect()
      const frac = Math.min(1, Math.max(0, (clientX - rect.left) / rect.width))
      return win.start + frac * span
    },
    [win, span]
  )

  const outputTimeFromClientX = useCallback((clientX: number) => {
    const rect = overlayRailRef.current?.getBoundingClientRect()
    if (!rect?.width || !outputDuration) return null
    return Math.min(1, Math.max(0, (clientX - rect.left) / rect.width)) * outputDuration
  }, [outputDuration])

  function startOverlayDrag(event: ReactMouseEvent, id: string, edge?: OverlayEdge) {
    event.stopPropagation()
    const anchor = outputTimeFromClientX(event.clientX)
    if (event.button !== 0 || anchor === null || rendering || suggesting) return
    event.preventDefault()
    setSelectedOverlay(id)
    dragRef.current = { kind: 'overlay', id, anchor, edge }
  }

  // ---- player mechanics ---------------------------------------------------
  // Throttled latest-wins seek: while the decoder is mid-seek, remember only
  // the newest target — continuous handle-drags stay smooth on a big file.
  const seekTo = useCallback((t: number) => {
    const v = videoRef.current
    if (!v) return
    if (v.seeking) {
      seekPending.current = t
    } else {
      v.currentTime = t
    }
  }, [])

  useEffect(() => {
    const v = videoRef.current
    if (!v) return
    const onSeeked = () => {
      if (seekPending.current !== null) {
        const t = seekPending.current
        seekPending.current = null
        v.currentTime = t
      }
    }
    v.addEventListener('seeked', onSeeked)
    return () => v.removeEventListener('seeked', onSeeked)
  }, [ctx?.media_path])

  // rAF loop: playhead position, time label, edit-preview jump-cuts,
  // stop at the out point. timeupdate fires ~4Hz — useless for an editor.
  useEffect(() => {
    let raf = 0
    const tick = () => {
      const v = videoRef.current
      const e = editRef.current
      if (v && e && win) {
        const t = v.currentTime
        if (playheadRef.current) {
          const frac = Math.min(1, Math.max(0, (t - win.start) / span))
          playheadRef.current.style.left = `${frac * 100}%`
        }
        // Vertical monitor: follow the camera trajectory — position the
        // source video inside the 9:16 stage so the crop rect fills it.
        const stage = stageRef.current
        const ranges = pausePreviewRef.current?.ranges
        const output = ranges ? projectSourceTime(t, ranges) : null
        const cue = output?.retained
          ? captionPreviewRef.current?.cues.find(item => item.start <= output.time && output.time < item.end) ?? null
          : null
        if (cue !== activeCaptionRef.current) {
          activeCaptionRef.current = cue
          setActiveCaption(cue)
        }
        if (stage && v.videoWidth && v.videoHeight) {
          const Ch = stage.clientHeight
          const traj = framingRef.current
          const frameTime = traj?.clock === 'output'
            ? output?.retained ? output.time : null
            : traj && t >= traj.source_start && t < traj.source_end ? t - traj.source_start : null
          let crop: number[]
          if (traj && traj.frames.length && frameTime !== null) {
            const idx = Math.min(traj.frames.length - 1, Math.max(0, Math.floor(frameTime * traj.fps)))
            crop = traj.frames[idx]
          } else {
            const w = Math.min(v.videoWidth, v.videoHeight * 9 / 16)
            const h = Math.min(v.videoHeight, v.videoWidth * 16 / 9)
            crop = [(v.videoWidth - w) / 2, (v.videoHeight - h) / 2, w, h]
          }
          const [cx, cy, , chh] = crop
          const s = Ch / chh
          v.style.width = `${v.videoWidth * s}px`
          v.style.maxWidth = 'none'
          v.style.transform = `translate(${-cx * s}px, ${-cy * s}px)`
        }
        setTimeLabel(`${fmt(t)} / out ${fmt(e.end)}`)
        const overlayPlayhead = overlayPlayheadRef.current
        if (overlayPlayhead && outputDurationRef.current > 0) {
          overlayPlayhead.style.left = `${100 * (output?.time ?? 0) / outputDurationRef.current}%`
        }
        const active = output?.retained
          ? e.overlays.filter(overlay => overlay.start <= output.time && output.time < overlay.end).map(overlay => overlay.id)
          : []
        if (active.length !== visibleOverlaysRef.current.length ||
            active.some((id, index) => id !== visibleOverlaysRef.current[index])) {
          visibleOverlaysRef.current = active
          setVisibleOverlays(active)
        }
        if (!v.paused) {
          if (!ranges) {
            v.pause()
            setPlaying(false)
          } else if (!v.seeking) {
            const next = ranges.find(([, end]) => t < end)
            if (!next) {
              v.pause()
              setPlaying(false)
              seekTo(ranges[0][0])
            } else if (t < next[0]) {
              seekTo(next[0])
            }
          }
        }
      }
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [win, span, seekTo])

  const togglePlay = useCallback(() => {
    const v = videoRef.current
    if (!v) return
    if (v.paused) {
      const ranges = pausePreviewRef.current?.ranges
      if (!ranges?.length) return
      const next = ranges.find(([, end]) => v.currentTime < end) ?? ranges[0]
      if (v.currentTime < next[0] || v.currentTime >= next[1]) seekTo(next[0])
      void v.play().then(() => setPlaying(!v.paused)).catch(() => setPlaying(false))
    } else {
      v.pause()
      setPlaying(false)
    }
  }, [seekTo])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.code === 'Space' && !(e.target instanceof HTMLElement && e.target.closest('input, textarea, select, button, summary, a, [contenteditable]'))) {
        e.preventDefault()
        togglePlay()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [togglePlay])

  // waveform path
  const wavePath = useMemo(() => {
    if (!ctx || !ctx.rms.length) return ''
    const max = Math.max(...ctx.rms, 0.001)
    const pts = ctx.rms.map((v, i) => {
      const x = (i / (ctx.rms.length - 1)) * 100
      return `${x.toFixed(2)},${(30 - (v / max) * 28).toFixed(1)}`
    })
    return `M0,30 L${pts.join(' L')} L100,30 Z`
  }, [ctx])

  useEffect(() => {
    function applyDrag(current: EditState, next: EditState) {
      dragBaseline.current ??= current
      editRef.current = next
      setEdit(next)
    }
    function onMove(e: MouseEvent) {
      const drag = dragRef.current
      const current = editRef.current
      if (!drag || !current || !win) return
      if (drag.kind === 'overlay') {
        const pointer = outputTimeFromClientX(e.clientX)
        const original = (dragBaseline.current ?? current).overlays.find(overlay => overlay.id === drag.id)
        const item = current.overlays.find(overlay => overlay.id === drag.id)
        if (pointer === null || !original || !item) return
        const timing = overlayTiming(original, pointer - drag.anchor, outputDuration, drag.edge)
        if (timing.start === item.start && timing.end === item.end) return
        applyDrag(current, {
          ...current,
          overlays: current.overlays.map(overlay => overlay.id === drag.id ? { ...overlay, ...timing } : overlay),
        })
        return
      }
      const t = fromClientX(e.clientX)
      if (drag.kind === 'bound-l' || drag.kind === 'bound-r') {
        const original = dragBaseline.current ?? current
        const minimum = Math.min(3, original.end - original.start)
        const start = drag.kind === 'bound-l' ? Math.max(win.start, Math.min(t, current.end - minimum)) : current.start
        const end = drag.kind === 'bound-r' ? Math.min(win.end, Math.max(t, current.start + minimum)) : current.end
        if (start === current.start && end === current.end) return
        const next = start === original.start && end === original.end
          ? original
          : { ...current, start, end, cut_policy: 'manual' as const, retained_ranges: null }
        applyDrag(current, next)
        seekTo(drag.kind === 'bound-l' ? start : end)
      } else if (drag.kind === 'scrub') {
        seekTo(t)
      }
    }
    function onMonitorMove(e: MouseEvent) {
      const md = monitorDragRef.current
      const stage = stageRef.current
      if (!md || !stage || !editRef.current) return
      const rect = stage.getBoundingClientRect()
      const iw = md.el.clientWidth
      const ih = md.el.clientHeight
      const nx = Math.min(1, Math.max(0, (e.clientX - rect.left - iw / 2) / Math.max(1, rect.width - iw)))
      const ny = Math.min(1, Math.max(0, (e.clientY - rect.top - ih / 2) / Math.max(1, rect.height - ih)))
      const cur = editRef.current
      applyDrag(cur, {
        ...cur,
        overlays: cur.overlays.map((o) => (o.id === md.id ? { ...o, x: nx, y: ny } : o))
      })
    }
    function onUp() {
      const before = dragBaseline.current
      const current = editRef.current
      const drag = dragRef.current
      const movedBound = drag?.kind === 'bound-l' || drag?.kind === 'bound-r'
      dragBaseline.current = null
      if (before && current && before !== current && redesignedUI) {
        setPast(previous => [...previous.slice(-39), before])
        setFuture([])
      }
      if (!redesignedUI && saveStatus !== 'conflict' && before && current && before !== current) {
        setSaveStatus('saving')
        saveQueue.enqueue(current)
      }
      if (movedBound) setDraggingBounds(false)
      dragRef.current = null
      monitorDragRef.current = null
    }
    window.addEventListener('mousemove', onMove)
    window.addEventListener('mousemove', onMonitorMove)
    window.addEventListener('mouseup', onUp)
    return () => {
      window.removeEventListener('mousemove', onMove)
      window.removeEventListener('mousemove', onMonitorMove)
      window.removeEventListener('mouseup', onUp)
    }
  }, [win, fromClientX, outputTimeFromClientX, outputDuration, seekTo, saveQueue, saveStatus])

  async function persist(next: EditState) {
    if(rendering || suggesting)return
    if (redesignedUI) {
      if (edit && JSON.stringify(edit) !== JSON.stringify(next)) setPast(previous => [...previous.slice(-39), edit])
      setFuture([])
      setEdit(next)
      return
    }
    setEdit(next)
    if (saveStatus === 'conflict') return
    setSaveStatus('saving')
    saveQueue.enqueue(next)
  }

  async function doRender() {
    if (!edit || !pausePreview || rendering || suggesting || saveStatus === 'conflict' || isDemoMode()) return
    setRendering(true)
    setRenderMsg('Starting…')
    setError(null)
    try {
      saveQueue.enqueue(edit)
      await saveQueue.flush()
      setSavedEdit(edit)
      setReviewChanges(false)
      await api.runEditRender(jobId, clipIndex, editRevision.current)
    } catch (error) {
      setRendering(false)
      if (error instanceof ClipEditConflict) {
        setSaveStatus('conflict')
        setSaveError(error.message)
      } else {
        setError(safeUserMessage(error instanceof Error ? error.message : null, 'Could not render this clip.'))
      }
    }
  }

  async function doSuggest(prefer: string) {
    if (!edit || rendering || suggesting || saveStatus === 'conflict') return
    setSuggesting(true)
    setError(null)
    try {
      const res = await trackClipEditWrite(editorIdentity, (async () => {
        saveQueue.enqueue(edit)
        await saveQueue.flush()
        return api.editTool<{ ok: boolean; edit?: EditState; edit_revision?: string; error?: string }>(
          jobId, 'suggest-visuals', { clip: clipIndex, prefer },
        )
      })())
      if (res.ok && res.edit) {
        editRevision.current = res.edit_revision ?? editRevision.current
        setEdit(res.edit)
        setSavedEdit(res.edit)
      } else setError(res.error ?? 'no visuals found')
    } catch (e) {
      if (!(e instanceof ClipEditConflict)) setError(String(e))
    } finally {
      setSuggesting(false)
    }
  }

  if (!ctx || !edit || !win) {
    return (
      <div className="editor-shell">
        <p className="mono editor-loading">{error ?? 'loading timeline…'}</p>
      </div>
    )
  }

  const baseline = savedEdit ?? ctx.edit
  const captionPresetId = edit.caption_preset ?? currentCaptions?.preview?.style?.preset_id ?? ctx.run_caption_preset
  const savedOverlays = new Map(baseline.overlays.map(overlay => [overlay.id, overlay]))
  const overlayImageUrl = (overlay: OverlayItem) => {
    const saved = savedOverlays.get(overlay.id)
    const draft = !saved || saved.image_path !== overlay.image_path || saved.source !== overlay.source
    return api.overlayImageUrl(jobId, clipIndex, overlay, draft)
  }
  const changed = JSON.stringify(baseline) !== JSON.stringify(edit)
  const changeLabels = [
    JSON.stringify([edit.start, edit.end]) !== JSON.stringify([baseline.start, baseline.end]) && 'Source range',
    edit.caption_preset !== baseline.caption_preset && 'Caption style',
    edit.camera_mode !== baseline.camera_mode && 'Camera',
    edit.remove_dead_space !== baseline.remove_dead_space && 'Pause trimming',
    JSON.stringify(edit.kept_pauses ?? []) !== JSON.stringify(baseline.kept_pauses ?? []) && 'Cuts',
    JSON.stringify(edit.overlays) !== JSON.stringify(baseline.overlays) && 'Visual overlays',
    JSON.stringify(edit.caption_corrections || []) !== JSON.stringify(baseline.caption_corrections || []) && 'Caption spelling',
  ].filter(Boolean)

  return (
    <div className="editor-shell editor-studio">
      <header className="editor-head">
        <button className="btn-ghost" onClick={() => {
          if (!changed || confirm('Some changes are not saved yet. Leave the editor?')) onClose()
        }}>← Back to clip</button>
        <span className="mono editor-title">
          Clip {String(clipIndex + 1).padStart(2, '0')} · {fmt(edit.start)}–{fmt(edit.end)} ·{' '}
          {(edit.end - edit.start).toFixed(1)}s source
        </span>
        <button className="btn-primary editor-render" onClick={redesignedUI ? () => setReviewChanges(value => !value) : doRender} disabled={rendering || suggesting || saveStatus === 'conflict' || !pausePreview || isDemoMode()} title={isDemoMode() ? 'Sample media: editing controls are available, rendering is disabled.' : undefined}>
          {isDemoMode() ? 'Demo · rendering off' : rendering ? 'Rendering…' : redesignedUI ? 'Re-render clip' : 'RE-RENDER CLIP'}
        </button>
      </header>
      {!redesignedUI && saveStatus !== 'conflict' && <div className="editor-save-status" role="status">
        <span>{saveStatus==='error'?'Changes could not be saved':changed?'Saving changes…':'Changes saved'}</span>
        {saveStatus==='error' && <button onClick={()=>{setSaveStatus('saving');saveQueue.enqueue(edit)}}>Retry save</button>}
      </div>}
      {saveError && <div className="editor-err" role="alert">
        <span>{saveError}</span>{' '}
        {saveStatus === 'conflict' && <button type="button" onClick={reload}>Discard draft and reload</button>}
      </div>}
      {redesignedUI && <div className="cz-editor-tools">
        <button type="button" className="pc-button" disabled={!past.length || rendering || suggesting} onClick={() => {
          setFuture(previous => [edit, ...previous]); setEdit(past[past.length - 1]); setPast(past.slice(0, -1))
        }}>Undo</button>
        <button type="button" className="pc-button" disabled={!future.length || rendering || suggesting} onClick={() => {
          setPast(previous => [...previous, edit]); setEdit(future[0]); setFuture(future.slice(1))
        }}>Redo</button>
        <span className="cz-muted">{changed ? 'Unsaved changes' : 'No unsaved changes'}</span>
      </div>}
      {redesignedUI && reviewChanges && <section className="cz-info cz-editor-confirm"><h2>Review changes</h2>
        <p>{changeLabels.length ? changeLabels.join(' · ') : 'Render again with the current settings.'}</p>
        <button className="cz-primary" type="button" onClick={() => void doRender()} disabled={rendering || suggesting || saveStatus === 'conflict' || !pausePreview}>Confirm re-render</button>
      </section>}
      {rendering && <p className="mono editor-msg">{renderMsg}</p>}
      {error && <p className="mono editor-err" role="alert">{redesignedUI ? safeUserMessage(error, 'Could not complete the edit.') : error}</p>}
      {!pausePreview && (currentResponse
        ? <div className="editor-save-status" role="alert">Could not update pause cuts. <button onClick={() => { setPauseResponse(null); setPauseRetry(value => value + 1) }}>Retry pause preview</button></div>
        : <p className="editor-save-status" role="status">Updating pause cuts…</p>)}
      {currentCaptions && !currentCaptions.preview && <div className="editor-save-status" role="alert">
        Caption preview unavailable. <button onClick={() => { setCaptionResponse(null); setCaptionRetry(value => value + 1) }}>Retry caption preview</button>
      </div>}
      {needsFraming && (currentFraming?.trajectory
        ? <p className="editor-save-status">Framing preview from saved analysis</p>
        : currentFraming
          ? <div className="editor-save-status" role="alert">Framing preview unavailable. <button onClick={() => { setFramingResponse(null); setFramingRetry(value => value + 1) }}>Retry framing preview</button></div>
          : <p className="editor-save-status" role="status">Updating framing…</p>)}

      <div className="editor-workbench" inert={rendering || suggesting}>
      {/* vertical output monitor: the 9:16 frame, camera-trajectory-following */}
      <div className="monitor-src-wrap">
        <div className="monitor-src-stage" ref={stageRef} onClick={togglePlay}>
          <video
            ref={videoRef}
            className="monitor-src"
            src={api.sourceMediaUrl(ctx)}
            preload={redesignedUI ? "metadata" : "auto"}
            muted={false}
            onLoadedMetadata={() => seekTo(edit.start)}
          />
          {/* overlay preview — EXACT render math: left = x*(W-w), top = y*(H-h) */}
          {pausePreview && edit.overlays.map((o) => {
            if (!visibleOverlays.includes(o.id)) return null
            const wPct = o.scale * 100
            return (
              <img
                key={o.id}
                src={overlayImageUrl(o)}
                className={`monitor-ov monitor-ov-live ${selectedOverlay === o.id ? 'ov-on' : ''}`}
                onMouseDown={(ev) => {
                  ev.stopPropagation()
                  ev.preventDefault()
                  setSelectedOverlay(o.id)
                  monitorDragRef.current = { id: o.id, el: ev.currentTarget }
                }}
                onClick={(ev) => ev.stopPropagation()}
                style={{
                  width: `${wPct}%`,
                  left: `calc(${o.x} * (100% - ${wPct}%))`,
                  top: `calc(${o.y} * (100% - var(--ovh-${o.id}, 30%)))`
                }}
                onLoad={(e) => {
                  // publish this image's rendered height fraction so the
                  // top calc matches ffmpeg's (H-h)*y exactly
                  const img = e.currentTarget
                  const stage = stageRef.current
                  if (stage && stage.clientHeight) {
                    stage.style.setProperty(
                      `--ovh-${o.id}`,
                      `${(img.clientHeight / stage.clientHeight) * 100}%`
                    )
                  }
                }}
                alt=""
              />
            )
          })}
          {/* Synchronized live caption overlay */}
          {(() => {
            if (!pausePreview || !activeCaption || !currentCaptions?.preview?.cues.includes(activeCaption)) return null
            const preset = (captionPresetForConfig(captionPresetId) ?? captionPresetForConfig(DEFAULT_CAPTION_PRESET)!).style
            const saved = currentCaptions.preview.style
            const position = activeCaption.position ?? saved?.position ?? preset.position
            const alignment = activeCaption.position ? 'center' : saved?.alignment ?? 'center'
            const anchor = { left: 0, center: 50, right: 100 }[alignment]
            const availableWidth = alignment === 'center' ? 2 * Math.min(position.x, 1 - position.x)
              : alignment === 'left' ? 1 - position.x : position.x
            const outline = saved?.stroke_width ?? preset.outline.width
            const shadow = saved?.shadow ?? preset.shadow.depth

            return (
              <div
                className="monitor-live-caption"
                style={{
                  position: 'absolute',
                  bottom: `${(1 - position.y) * 100}%`,
                  left: `${position.x * 100}%`,
                  transform: `translateX(-${anchor}%)`,
                  width: 'max-content',
                  maxWidth: `${Math.min(.88, availableWidth) * 100}%`,
                  zIndex: 4,
                  textAlign: alignment,
                  pointerEvents: 'none',
                  display: 'flex',
                  flexWrap: 'wrap',
                  justifyContent: { left: 'flex-start', center: 'center', right: 'flex-end' }[alignment],
                  gap: '6px 8px',
                  fontFamily: saved?.font ?? preset.font_family,
                  fontSize: (saved?.size ?? preset.font_size) / 5.625,
                  fontWeight: saved?.font_weight ?? preset.font_weight,
                  textTransform: (saved?.uppercase ?? preset.uppercase) ? 'uppercase' : 'none'
                }}
              >
                {activeCaption.words.map((word, idx) => {
                  const isActive = activeCaption.active === idx
                  const color = cleanCaptionColor(isActive ? saved?.active_color ?? preset.emphasis_color : saved?.base_color ?? preset.base_color)
                  return (
                    <span
                      key={idx}
                      style={{
                        color,
                        WebkitTextFillColor: color,
                        fontStyle: 'normal',
                        letterSpacing: '0.03em',
                        WebkitTextStroke: `${outline / 5.625}px ${saved?.stroke_color ?? preset.outline.color}`,
                        textShadow: shadow ? `0 1px ${shadow}px ${saved?.shadow_color ?? preset.shadow.color}` : undefined,
                        display: 'inline-block',
                        transition: 'transform 0.08s ease',
                        paintOrder: 'stroke fill',
                        marginBottom: '2px'
                      }}
                    >
                      {word}
                    </span>
                  )
                })}
              </div>
            )
          })()}
        </div>
        <div className="monitor-src-bar">
          <button className="play-btn" onClick={togglePlay} disabled={!pausePreview} aria-label={playing ? 'Pause preview' : 'Play preview'}>
            {playing ? '❚❚' : '▶'}
          </button>
          <span className="mono play-time">{timeLabel}</span>
          <span className="mono play-hint">space = play/pause · drag handles to scrub · click timeline to seek</span>
        </div>
      </div>

      {/* style row */}
      <div className="editor-styles">
        <header className="editor-inspector-heading"><h2>Clip settings</h2><p>Captions and framing</p></header>
        <nav className="editor-inspector-tabs" aria-label="Editor settings">
          <button type="button" aria-pressed={settingsTab === 'captions'} onClick={() => setSettingsTab('captions')}>Captions</button>
          <button type="button" aria-pressed={settingsTab === 'framing'} onClick={() => setSettingsTab('framing')}>Framing</button>
        </nav>
        {settingsTab==='captions' && <CaptionCorrectionPanel words={ctx.words.filter(word=>word.start>=edit.start && word.start<edit.end)} corrections={edit.caption_corrections || []} onChange={corrections=>void persist({...edit,caption_corrections:corrections})} onSeek={seekTo} disabled={rendering} />}
        <span className="opt-label" hidden={settingsTab !== 'captions'}>Caption style</span>
        {settingsTab === 'captions' && PRESETS.map((p) => (
          <button
            key={p}
            className={`opt ${captionPresetId === p ? 'opt-on' : ''}`}
            aria-pressed={captionPresetId === p}
            onClick={() => persist({ ...edit, caption_preset: p })}
          >
            <CaptionPresetPreview style={(captionPresetForConfig(p) ?? captionPresetForConfig(DEFAULT_CAPTION_PRESET)!).style} /><span>{captionPresetForConfig(p)?.name || p.replaceAll('_', ' ')}</span>
          </button>
        ))}
        <span className="opt-label editor-camera-label" hidden={settingsTab !== 'framing'}>Framing</span>
        {settingsTab === 'framing' && CAMERAS.map((c) => (
          <button
            key={c}
            className={`opt ${(edit.camera_mode ?? ctx.run_camera_mode ?? 'cut') === c ? 'opt-on' : ''}`}
            aria-pressed={(edit.camera_mode ?? ctx.run_camera_mode ?? 'cut') === c}
            onClick={() => persist({ ...edit, camera_mode: c })}
          >
            {({ cut: 'Switch speakers', pan: 'Follow speaker', locked: 'Fixed frame' } as Record<string, string>)[c] || c}
          </button>
        ))}
        <button
          className={`opt ${edit.remove_dead_space ? 'opt-on' : ''}`}
          hidden={settingsTab !== 'framing'}
          aria-pressed={edit.remove_dead_space}
          onClick={() => persist({ ...edit, remove_dead_space: !edit.remove_dead_space,cut_policy:'manual',retained_ranges:null })}
        >
          Trim pauses
        </button>
        {settingsTab==='framing' && inherited && <p className="editor-cut-policy">Saved generated cuts are preserved. Changing the source range or pause trimming switches to manual cuts.</p>}
      </div>

      {/* timeline */}
      </div>
      <div
        className="timeline"
        inert={rendering || suggesting}
        ref={railRef}
        onMouseDown={(e) => {
          seekTo(fromClientX(e.clientX))
          dragRef.current = { kind: 'scrub' }
        }}
      >
        <div className="tl-playhead" ref={playheadRef} />
        {/* waveform */}
        <svg className="tl-wave" viewBox="0 0 100 30" preserveAspectRatio="none">
          <path d={wavePath} fill="rgba(255,178,36,0.25)" />
        </svg>

        {/* out-of-bounds shade */}
        <div className="tl-shade" style={{ left: 0, width: `${toPx(edit.start)}%` }} />
        <div className="tl-shade" style={{ left: `${toPx(edit.end)}%`, right: 0 }} />

        {/* dead-space cuts */}
        {pausePreview?.cuts.map((cut, i) => {
            const adjustable = !cut.kept && !inherited
            return (
              <div
                key={`${cut.start}:${cut.end}:${i}`}
                className={`tl-cut ${cut.active ? 'tl-cut-on' : 'tl-cut-off'}`}
                style={{ left: `${toPx(cut.start)}%`, width: `${Math.max(0.4, toPx(cut.end) - toPx(cut.start))}%` }}
                title={adjustable ? `${cut.reason} — click to ${cut.active ? 'keep' : 'cut'}` : cut.reason}
                onClick={() => {
                  if (!adjustable) return
                  const kept = edit.kept_pauses ?? []
                  const next: SourceRange[] = cut.active
                    ? [...kept, [cut.start, cut.end]]
                    : kept.filter((_, index) => !cut.kept_pause_indexes.includes(index))
                  persist({ ...edit, kept_pauses: next, disabled_cuts: [] })
                }}
              />
            )
          })}

        {/* word blocks */}
        <div className="tl-words">
          {ctx.words.map((w, i) => (
            <span
              key={i}
              className={`tl-word ${w.start >= edit.start && w.start < edit.end ? '' : 'tl-word-out'}`}
              style={{ left: `${toPx(w.start)}%`, width: `${Math.max(0.3, toPx(w.end) - toPx(w.start))}%` }}
              title={`${correctedCaption(w,edit.caption_corrections || [])} @ ${fmt(w.start)}`}
            />
          ))}
        </div>

        {/* event badges */}
        {ctx.events.map((e, i) => (
          <span
            key={i}
            className="tl-event"
            style={{ left: `${toPx(e.start)}%` }}
            title={`${e.type} ${fmt(e.start)}`}
          >
            {e.type === 'laugh' ? '😂' : e.type === 'gasp' ? '😮' : '◆'}
          </span>
        ))}

        {/* bounds handles */}
        <div
          className="tl-handle"
          style={{ left: `${toPx(edit.start)}%` }}
          onMouseDown={(e) => {
            e.stopPropagation()
            dragRef.current = { kind: 'bound-l' }
            setDraggingBounds(true)
          }}
        />
        <div
          className="tl-handle tl-handle-r"
          style={{ left: `${toPx(edit.end)}%` }}
          onMouseDown={(e) => {
            e.stopPropagation()
            dragRef.current = { kind: 'bound-r' }
            setDraggingBounds(true)
          }}
        />
      </div>

      {/* overlay track */}
      <div className="ov-track" inert={rendering || suggesting}>
        <span className="opt-label">Visuals · edited time</span>
        <div
          className="ov-rail"
          ref={overlayRailRef}
          onMouseDown={(event) => {
            const outputTime = outputTimeFromClientX(event.clientX)
            if (event.button === 0 && outputTime !== null && pausePreview) {
              seekTo(sourceAtOutputTime(outputTime, pausePreview.ranges))
            }
          }}
        >
          {edit.overlays.map((o) => {
            if (o.start >= outputDuration) return null
            const end = Math.min(o.end, outputDuration)
            return (
              <div
                key={o.id}
                className={`ov-item ${selectedOverlay === o.id ? 'ov-on' : ''}`}
                style={{ left: `${100 * o.start / outputDuration}%`, width: `${100 * (end - o.start) / outputDuration}%` }}
                onMouseDown={(event) => startOverlayDrag(event, o.id)}
                title={`${o.query} (${o.source})`}
              >
                <span
                  className="ov-edge"
                  onMouseDown={(event) => startOverlayDrag(event, o.id, 'l')}
                />
                <span className="ov-label">{o.query.slice(0, 18)}</span>
                <span
                  className="ov-edge ov-edge-r"
                  onMouseDown={(event) => startOverlayDrag(event, o.id, 'r')}
                />
              </div>
            )
          })}
          {outputDuration > 0 && <div className="ov-playhead" ref={overlayPlayheadRef} aria-hidden="true" />}
        </div>
        <div className="ov-actions">
          <button className="btn-secondary" onClick={() => doSuggest('pexels')} disabled={!pausePreview || suggesting || saveStatus === 'conflict'}>
            {suggesting ? 'planning…' : '✚ suggest visuals (stock)'}
          </button>
          <button className="btn-secondary" onClick={() => doSuggest('gemini')} disabled={!pausePreview || suggesting || saveStatus === 'conflict'}>
            ✚ suggest (AI-generated)
          </button>
        </div>
      </div>

      {/* all visuals, always listed */}
      {edit.overlays.length > 0 && (
        <div className="ov-cards">
          {edit.overlays.map((o) => (
            <div
              key={o.id}
              className={`ov-card ${selectedOverlay === o.id ? 'ov-on' : ''}`}
              onClick={() => setSelectedOverlay(o.id)}
            >
              <img src={overlayImageUrl(o)} className="ov-card-thumb" alt={o.query} />
              <div className="ov-card-body">
                <span className="mono ov-card-title">
                  {o.query.slice(0, 30)} · {fmt(o.start)}–{fmt(o.end)}
                </span>
                <div className="ov-card-row">
                  {ANIMS.map((a) => (
                    <button
                      key={a}
                      className={`opt ${o.animation === a ? 'opt-on' : ''}`}
                      onClick={(e) => {
                        e.stopPropagation()
                        persist({
                          ...edit,
                          overlays: edit.overlays.map((x) => (x.id === o.id ? { ...x, animation: a } : x))
                        })
                      }}
                    >
                      {a}
                    </button>
                  ))}
                  <button
                    className="opt"
                    onClick={(e) => {
                      e.stopPropagation()
                      persist({
                        ...edit,
                        overlays: edit.overlays.map((x) =>
                          x.id === o.id ? { ...x, scale: Math.max(0.15, x.scale - 0.06) } : x
                        )
                      })
                    }}
                  >
                    −
                  </button>
                  <span className="mono">{Math.round(o.scale * 100)}%</span>
                  <button
                    className="opt"
                    onClick={(e) => {
                      e.stopPropagation()
                      persist({
                        ...edit,
                        overlays: edit.overlays.map((x) =>
                          x.id === o.id ? { ...x, scale: Math.min(0.85, x.scale + 0.06) } : x
                        )
                      })
                    }}
                  >
                    +
                  </button>
                  <button
                    className="opt ov-delete"
                    onClick={(e) => {
                      e.stopPropagation()
                      setSelectedOverlay(null)
                      persist({ ...edit, overlays: edit.overlays.filter((x) => x.id !== o.id) })
                    }}
                  >
                    ✕
                  </button>
                </div>
                {outputDuration > 0 && o.start >= outputDuration
                  ? <button className="opt" onClick={() => {
                    const start = Math.max(0, outputDuration - (o.end - o.start))
                    persist({ ...edit, overlays: edit.overlays.map(item =>
                      item.id === o.id ? { ...item, start, end: outputDuration } : item) })
                  }}>Move into clip</button>
                  : <span className="ov-card-hint">Drag the image in the monitor to reposition it</span>}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
