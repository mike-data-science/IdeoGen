import { redesignedUI, safeUserMessage } from '../design-system/redesign'
import { useEffect, useState } from 'react'
import { api } from '../api'
import type { GenerationConfig } from '../types'
import { DEFAULT_CAPTION_PRESET } from '../creativePresets'
import { TEMPLATES, applyTemplate, templateFor } from '../creativeTemplates'
import { logoPosition, type Alignment } from '../layoutPlacement'
import TemplatePreview from './TemplatePreview'
import GoldRetentionModal from './GoldRetentionModal'
import { LearnedStyleCards, LearnedStyleComparison, type LearnedStyle } from './LearnedStyles'
import demoFrame from '../assets/demo/podcast-landscape.jpg'
import './CreativeSetupV2.css'

interface Props {
  source: string
  file: File | null
  requestError: string | null
  onSourceChange: (source: string) => void
  onBack: () => void
  onProcess: (config: GenerationConfig) => Promise<void>
}

type Overrides = {
  remove_silences?: boolean
  enable_sound_design?: boolean
  enable_visual_callouts?: boolean
  find_clip_moment?: string
  logo_alignment?: { vertical: Alignment; horizontal: Alignment }
  logo?: { name: string; data_url: string; enabled: boolean; aspect_ratio: number } | null
  scales?: { logo?: number }
  manual_choices?: { crop?: boolean }
}

const lengths = [
  { label: 'Any length', min_seconds: null, max_seconds: null },
  { label: 'Under 30s', min_seconds: null, max_seconds: 30 },
  { label: '30–60s', min_seconds: 30, max_seconds: 60 },
  { label: '60–90s', min_seconds: 60, max_seconds: 90 },
  { label: '90s–3min', min_seconds: 90, max_seconds: 180 },
  { label: '3min+', min_seconds: 180, max_seconds: null },
]

const setupPresetKey = 'ideogen:setup-preset:v1'

function savedSetupPreset(): Partial<GenerationConfig> | null {
  try {
    const data = JSON.parse(localStorage.getItem(setupPresetKey) || 'null')
    return data && typeof data === 'object' && data.config_version === 1 ? data : null
  } catch { return null }
}

const defaultAlignment = { vertical: 'start', horizontal: 'end' } as const
const alignmentLabels = {
  vertical: { start: 'Top', center: 'Middle', end: 'Bottom' },
  horizontal: { start: 'Left', center: 'Center', end: 'Right' },
}
const baseLayout = { clipping_style: 'talking_head' } as const

function Toggle({ checked, onChange, label }: {
  checked: boolean
  onChange: (enabled: boolean) => void
  label: string
}) {
  return (
    <label className="cs-toggle">
      {label}
      <input type="checkbox" role="switch" checked={checked} onChange={event => onChange(event.target.checked)} />
    </label>
  )
}

function useSourcePreview(file: File | null, source: string) {
  const [preview, setPreview] = useState<{
    file: File | null; source: string; frame: string; width: number; height: number; duration?: number; isThumbnail?: boolean
  } | null>(null)
  const [cachedSource, setCachedSource] = useState<{ source: string; jobId: string } | null>(null)

  useEffect(() => {
    let active = true
    const video = document.createElement('video')
    video.muted = true
    video.playsInline = true
    video.preload = 'auto'
    const objectUrl = file ? URL.createObjectURL(file) : undefined
    let videoFrameReady = false

    function load(url: string) {
      if (!active) return
      video.onloadeddata = () => {
        if (active) video.currentTime = Math.min(0.5, video.duration / 2) || 0
      }
      video.onseeked = () => {
        if (!active || !video.videoWidth) return
        const canvas = document.createElement('canvas')
        canvas.width = Math.min(1280, video.videoWidth)
        canvas.height = Math.round(canvas.width * video.videoHeight / video.videoWidth)
        try {
          const context = canvas.getContext('2d')
          if (!context) return
          context.drawImage(video, 0, 0, canvas.width, canvas.height)
          videoFrameReady = true
          setPreview({ file, source, frame: canvas.toDataURL('image/jpeg', .85), width: video.videoWidth, height: video.videoHeight, duration: video.duration })
        } catch {
          // Some sources cannot be decoded or painted by the browser.
        }
      }
      video.src = url
    }

    if (objectUrl) {
      load(objectUrl)
    } else if (source) {
      void api.listJobs().then(async jobs => {
        const matches = jobs.filter(item => item.source === source)
        const job = matches.find(item => item.ingested)
        if (!active) return
        const thumbnail = matches.find(item => item.thumbnail_url?.includes('/maxresdefault.jpg'))
          ?.thumbnail_url || matches.find(item => item.thumbnail_url)?.thumbnail_url
        if (thumbnail) {
          const image = new Image()
          image.onload = () => {
            if (!active || videoFrameReady) return
            setPreview({ file, source, frame: thumbnail, width: image.naturalWidth, height: image.naturalHeight, isThumbnail: true })
          }
          image.src = thumbnail
        }
        if (!job) return
        const result = await api.jobResults(job.id)
        if (!active) return
        if (result.cached_source_available) setCachedSource({ source, jobId: job.id })
        if (result.ingest?.media_path) load(api.fileUrl(result.ingest.media_path))
      }).catch(() => undefined)
    }

    return () => {
      active = false
      video.onloadeddata = null
      video.onseeked = null
      video.removeAttribute('src')
      video.load()
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [file, source])

  return {
    preview: preview?.file === file && preview.source === source ? preview : null,
    cachedJobId: !file && cachedSource?.source === source ? cachedSource.jobId : undefined,
  }
}

export default function CreativeSetupV2({ source, file, requestError, onSourceChange, onBack, onProcess }: Props) {
  const [config, setConfig] = useState<GenerationConfig>({
    config_version: 1,
    layout: baseLayout,
    captions: { enabled: true, preset_id: DEFAULT_CAPTION_PRESET },
    title_hook: { enabled: true, mode: 'generated' },
    broll: { mode: 'balanced' },
    user_overrides: { remove_silences: true, logo_alignment: defaultAlignment },
  })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [showGoldModal, setShowGoldModal] = useState(false)
  const [referencesOpen, setReferencesOpen] = useState(false)
  const [learned, setLearned] = useState<LearnedStyle[]>([])
  const [selectedLearned, setSelectedLearned] = useState<LearnedStyle | null>(null)
  const [stylesLoading, setStylesLoading] = useState(true)
  const [stylesError, setStylesError] = useState<string | null>(null)
  const [presetMessage, setPresetMessage] = useState('')
  const [previewSource, setPreviewSource] = useState(source.trim())
  const { preview, cachedJobId } = useSourcePreview(file, previewSource)
  const currentPreview = file || previewSource === source.trim() ? preview : null
  const { frame = demoFrame, width = 1920, height = 1080 } = currentPreview ?? {}
  const sourceWidth = currentPreview?.isThumbnail ? 1920 : width
  const sourceHeight = currentPreview?.isThumbnail ? 1080 : height
  const overrides: Overrides = config.user_overrides || {}
  const templateId = config.layout?.template_id
  const isBase = !selectedLearned && !templateId
  const isBundle = !selectedLearned && templateId === 'ideogen'
  const alignment = overrides.logo_alignment || defaultAlignment
  const logoSize = overrides.scales?.logo ?? 1
  const logo = overrides.logo
  const previewLogo = logo
    ? { ...logoPosition(alignment.vertical, alignment.horizontal, logoSize, logo.aspect_ratio), src: logo.data_url, size: logoSize }
    : undefined
  const headlineEnabled = config.title_hook?.enabled !== false
  const headline = headlineEnabled ? config.title_hook?.manual_text || 'The moment everything changed' : ''
  const caption = config.captions?.enabled !== false ? 'Everything changed' : ''
  const selectedLength = lengths.findIndex(({ min_seconds, max_seconds }) =>
    min_seconds === config.clip_length?.min_seconds && max_seconds === config.clip_length?.max_seconds)

  useEffect(() => {
    if (!referencesOpen) return
    let active = true
    void api.learnedStyles()
      .then(result => { if (active) setLearned(result.styles) })
      .catch(() => { if (active) setStylesError('Reference styles could not be loaded.') })
      .finally(() => { if (active) setStylesLoading(false) })
    return () => { active = false }
  }, [referencesOpen])

  function updateOverrides(changes: Overrides) {
    setConfig(current => ({ ...current, user_overrides: { ...current.user_overrides, ...changes } }))
  }

  function chooseTemplate(id: string) {
    setSelectedLearned(null)
    setConfig(current => applyTemplate(current, id, sourceWidth, sourceHeight))
  }

  function chooseBase() {
    setSelectedLearned(null)
    setConfig(current => {
      const { source_crop, layout, captions, title_hook, user_overrides, ...rest } = current
      const {
        caption_settings, caption_settings_manual_fields, positions, scales, side_inset, background,
        style_owned_crop, source_crop_pending, media_fit, ...keep
      } = user_overrides || {}
      return {
        ...rest,
        layout: baseLayout,
        captions: { enabled: captions?.enabled, preset_id: DEFAULT_CAPTION_PRESET },
        title_hook: { enabled: title_hook?.enabled, manual_text: title_hook?.manual_text, mode: title_hook?.mode },
        user_overrides: keep,
      }
    })
  }

  function selectLearned(style: LearnedStyle) {
    setSelectedLearned(style)
    if (!style.execution_enabled) return
    setConfig(current => {
      const { template_id, clip_style_preset_id, ...layout } = current.layout || {}
      const options: Overrides = current.user_overrides || {}
      return {
        ...current,
        layout: { ...layout, learned_template_id: style.template_id },
        source_crop: options.manual_choices?.crop ? current.source_crop : undefined,
        user_overrides: { ...current.user_overrides, source_crop_pending: false },
      }
    })
  }

  async function refreshStyles() {
    setStylesLoading(true)
    setStylesError(null)
    try {
      const result = await api.rebuildLearnedStyles()
      setLearned(result.styles)
      if (selectedLearned) {
        const updated = result.styles.find(style => style.template_id === selectedLearned.template_id)
        if (updated) selectLearned(updated)
        else chooseBase()
      }
    } catch {
      setStylesError('Could not refresh reviewed styles.')
    } finally {
      setStylesLoading(false)
    }
  }

  function uploadLogo(image?: File) {
    if (!image) return
    const reader = new FileReader()
    reader.onload = () => {
      const url = String(reader.result)
      const logoImage = new Image()
      logoImage.onload = () => updateOverrides({
        logo: { name: image.name, data_url: url, enabled: true, aspect_ratio: logoImage.width / logoImage.height },
      })
      logoImage.onerror = () => setError('This image could not be opened. Try a PNG, JPEG, or WebP.')
      logoImage.src = url
    }
    reader.readAsDataURL(image)
  }

  async function save() {
    if (saving || (!file && !source.trim()) || selectedLearned?.execution_enabled === false) return
    setSaving(true)
    setError(null)
    try {
      const next = templateId && !selectedLearned ? applyTemplate(config, templateId, sourceWidth, sourceHeight) : config
      await onProcess({
        ...next,
        user_overrides: {
          ...next.user_overrides,
          ...(cachedJobId && previewSource === source.trim() ? { cached_source_job_id: cachedJobId } : {}),
        },
      })
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not create clips. Try again.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="creative-v3 media-gallery-theme">
      <header className="cs-header">
        <div className="cs-header-inner">
          <button type="button" className="cs-back" onClick={onBack} disabled={saving}>← Back</button>
          <strong>IDEOGEN</strong>
          <button type="button" className="cs-save" disabled={saving || (!file && !source.trim()) || selectedLearned?.execution_enabled === false} onClick={save}>
            {saving ? 'Starting…' : 'Create clips'}
          </button>
        </div>
      </header>

      <main className="cs-main">
        <div className="cs-intro">
          <h1>Set up your clips</h1>
          {file ? <p className="cs-source-name">{file.name}</p> : (
            <label className="cs-source-field">
              <span>Video link</span>
              <input value={source} type="url" inputMode="url" placeholder="Paste a video link" onChange={event => onSourceChange(event.target.value)} onBlur={() => {
                if (source.trim() !== previewSource) setPreviewSource(source.trim())
              }} />
            </label>
          )}
        </div>
        {(error || requestError) && <p className="cs-error" role="alert">{redesignedUI ? safeUserMessage(error || requestError, 'Could not start this project. Check the source and try again.') : error || requestError}</p>}
        <div className="cs-workspace">
          <section className="cs-preview-workspace" aria-label="Clip preview">
            <div className="cs-preview-label">
              <strong>{selectedLearned?.name || (isBundle ? 'All layouts' : templateId ? templateFor(templateId).name : 'Clean vertical')}</strong>
              <span>{currentPreview?.isThumbnail ? 'Source thumbnail' : currentPreview ? 'Source frame' : 'Example preview'}</span>
            </div>
            <div className={selectedLearned ? 'cs-template-comparison' : 'cs-template-live'}>
              {selectedLearned ? (
                <LearnedStyleComparison style={selectedLearned} src={frame} width={width} height={height} headline={headline} caption={caption} />
              ) : (
                <TemplatePreview id={templateId || 'dylan_dna'} typographyOnly={!templateId} src={frame} width={width} height={height} headline={headline} caption={caption} logo={previewLogo} />
              )}
            </div>
          </section>

          <div className="cs-controls">
            {redesignedUI && <section className="cz-setup-step">
              <h2>Source and range</h2>
              <p>{file?.name || (source ? 'Linked video' : 'Add a video to get started.')}</p>
              {(file || source) && <p className="cz-muted">Search the full video{currentPreview?.duration && Number.isFinite(currentPreview.duration) ? ` · ${Math.round(currentPreview.duration / 60)} min` : ''}</p>}
            </section>}
            {redesignedUI && <section className="cz-setup-step">
              <h2>Moments</h2>
              <label className="cs-select-row">Clip length
                <select value={Math.max(0, selectedLength)} onChange={event => {
                  const { min_seconds, max_seconds } = lengths[Number(event.target.value)]
                  setConfig(current => ({ ...current, clip_length: { min_seconds, max_seconds } }))
                }}>
                  {lengths.map((length, index) => <option value={index} key={length.label}>{length.label}</option>)}
                </select>
              </label>
              <label className="cs-select-row">Maximum clips
                <select value={config.target_clip_count ?? ''} onChange={event => setConfig(current => ({ ...current, target_clip_count: event.target.value ? Number(event.target.value) : null }))}>
                  <option value="">Automatic</option>
                  {Array.from({ length: 12 }, (_, i) => <option value={i + 1} key={i}>Up to {i + 1}</option>)}
                </select>
              </label>
            </section>}
            <section className="cs-layout-picker" aria-labelledby="cs-layout-title">
              <h2 id="cs-layout-title">Choose a layout</h2>
              <div className="cs-quick-layouts">
                <button type="button" aria-pressed={isBase} onClick={chooseBase}>
                  <strong>Clean vertical</strong><span>Dylan captions</span>
                </button>
                <button type="button" aria-pressed={isBundle} onClick={() => chooseTemplate('ideogen')}>
                  <strong>All layouts</strong><span>Multiple versions per clip</span>
                </button>
              </div>
              <div className="cs-template-gallery">
                {TEMPLATES.map(template => (
                  <button type="button" key={template.id} data-template-id={template.id}
                    aria-pressed={!selectedLearned && templateId === template.id} onClick={() => chooseTemplate(template.id)}>
                    <div aria-hidden="true"><TemplatePreview id={template.id} src={frame} width={width} height={height} headline="The turning point" caption="Everything changed" /></div>
                    <strong>{template.id === 'dylan_dna' ? 'Dylan' : template.name}</strong>
                  </button>
                ))}
              </div>
            </section>

            <div className="cs-settings">
              <details>
                <summary>{redesignedUI ? 'Look' : 'Clip settings'} <small>{redesignedUI ? 'Captions and headline' : 'Length, captions, headline'}</small></summary>
                <div className="cs-detail-body">
                  {!redesignedUI && <><div className="cs-select-row">
                    <label htmlFor="cs-clip-length">Clip length</label>
                    <select id="cs-clip-length" value={Math.max(0, selectedLength)} onChange={event => {
                      const { min_seconds, max_seconds } = lengths[Number(event.target.value)]
                      setConfig(current => ({ ...current, clip_length: { min_seconds, max_seconds } }))
                    }}>
                      {lengths.map((length, index) => <option value={index} key={length.label}>{length.label}</option>)}
                    </select>
                  </div>
                  <label className="cs-text-field">
                    Moment to find <small>Optional</small>
                    <input value={overrides.find_clip_moment || ''} onChange={event => updateOverrides({ find_clip_moment: event.target.value })} placeholder="When they talk about…" />
                  </label></>}
                  <Toggle label="Captions" checked={config.captions?.enabled !== false}
                    onChange={enabled => setConfig(current => ({ ...current, captions: { ...current.captions, enabled } }))} />
                  <Toggle label="Hook headline" checked={headlineEnabled}
                    onChange={enabled => setConfig(current => ({ ...current, title_hook: { ...current.title_hook, enabled } }))} />
                  {headlineEnabled && <label className="cs-text-field">Headline text
                    <input maxLength={180} value={config.title_hook?.manual_text || ''} placeholder="Generated automatically" onChange={event => {
                      const manual_text = event.target.value
                      setConfig(current => ({
                        ...current,
                        title_hook: { ...current.title_hook, manual_text: manual_text || null, mode: manual_text.trim() ? 'manual' : 'generated' },
                      }))
                    }} />
                  </label>}
                </div>
              </details>

              <details>
                <summary>Branding <small>{logo?.name || 'Add a logo'}</small></summary>
                <div className="cs-detail-body">
                  <label className="cs-text-field">{logo ? 'Replace logo' : 'Upload logo'}
                    <input type="file" accept="image/*" onChange={event => uploadLogo(event.target.files?.[0])} />
                  </label>
                  {logo && <>
                    {(['vertical', 'horizontal'] as const).map(axis => (
                      <label className="cs-select-row" key={axis}>
                        {axis === 'vertical' ? 'Vertical position' : 'Horizontal position'}
                        <select aria-label={axis === 'vertical' ? 'Vertical position' : 'Horizontal position'} value={alignment[axis]} onChange={event => updateOverrides({ logo_alignment: { ...alignment, [axis]: event.target.value as Alignment } })}>
                          {(['start', 'center', 'end'] as const).map(value => <option key={value} value={value}>{alignmentLabels[axis][value]}</option>)}
                        </select>
                      </label>
                    ))}
                    <label className="cs-select-row">Logo size
                      <input type="range" min=".15" max="2" step=".05" value={logoSize} onChange={event => updateOverrides({ scales: { ...overrides.scales, logo: Number(event.target.value) } })} />
                    </label>
                    <button type="button" className="cs-secondary" onClick={() => updateOverrides({ logo: null })}>Remove logo</button>
                  </>}
                </div>
              </details>

              <details>
                <summary>Editing tools <small>B-roll, sound, callouts</small></summary>
                <div className="cs-detail-body">
                  <Toggle label="Automatic B-roll" checked={config.broll?.mode !== 'off'} onChange={enabled => setConfig(current => ({
                    ...current, broll: { ...current.broll, mode: enabled ? 'balanced' : 'off' },
                  }))} />
                  <Toggle label="Trim optional silences" checked={overrides.remove_silences !== false} onChange={remove_silences => updateOverrides({ remove_silences })} />
                  <Toggle label="Sound effects" checked={overrides.enable_sound_design !== false} onChange={enable_sound_design => updateOverrides({ enable_sound_design })} />
                  <Toggle label="Visual callouts" checked={overrides.enable_visual_callouts !== false} onChange={enable_visual_callouts => updateOverrides({ enable_visual_callouts })} />
                </div>
              </details>

              <details onToggle={event => { if (event.currentTarget.open) setReferencesOpen(true) }}>
                <summary>{redesignedUI ? 'Advanced' : 'Reference styles'}{redesignedUI && <small>Learned styles</small>}</summary>
                <div className="cs-detail-body">
                  {referencesOpen && <LearnedStyleCards styles={learned} selected={selectedLearned?.template_id}
                    onSelect={selectLearned} onRefresh={refreshStyles} loading={stylesLoading} error={stylesError} />}
                  <button type="button" className="cs-secondary" onClick={() => setShowGoldModal(true)}>{redesignedUI ? 'Inspect reference edits' : 'Gold DNA reference'}</button>
                </div>
              </details>
            </div>
            {redesignedUI && <section className="cz-setup-step">
              <h2>Review and create</h2>
              <p>{isBundle ? 'All layouts' : templateId ? templateFor(templateId).name : 'Clean vertical'} · {lengths[Math.max(0, selectedLength)].label}</p>
              <p className="cz-muted">{config.captions?.enabled === false ? 'Captions off' : 'Captions on'} · {headlineEnabled ? 'Headline on' : 'Headline off'}</p>
              <div className="cz-review-actions">
                <button type="button" className="pc-button" disabled={!!selectedLearned} onClick={() => {
                  const { config_version, layout, captions, title_hook, clip_length, target_clip_count, broll } = config
                  const preset = {
                    config_version, layout, captions, title_hook, clip_length, target_clip_count,
                    broll: broll && { mode: broll.mode },
                    user_overrides: { remove_silences: overrides.remove_silences, enable_sound_design: overrides.enable_sound_design, enable_visual_callouts: overrides.enable_visual_callouts },
                  }
                  try { localStorage.setItem(setupPresetKey, JSON.stringify(preset)); setPresetMessage('Preset saved on this device.') }
                  catch { setPresetMessage('This browser could not save the preset.') }
                }}>Save preset</button>
                <button type="button" className="pc-button" disabled={!!selectedLearned} onClick={() => {
                  const preset = savedSetupPreset()
                  if (!preset) { setPresetMessage('No preset saved on this device.'); return }
                  setConfig(current => ({ ...current, ...preset, user_overrides: { ...current.user_overrides, ...preset.user_overrides } }))
                  setPresetMessage('Saved preset applied.')
                }}>Use saved preset</button>
              </div>
              {presetMessage && <p role="status">{presetMessage}</p>}
              <button type="button" className="cs-save cz-primary" disabled={saving || (!file && !source.trim()) || selectedLearned?.execution_enabled === false} onClick={save}>{saving ? 'Starting…' : 'Create clips'}</button>
            </section>}
            {selectedLearned?.execution_enabled === false && <p className="cs-muted">This reference is available for preview. Pick an approved style or a layout to create clips.</p>}
          </div>
        </div>
      </main>
      {showGoldModal && <GoldRetentionModal onClose={() => setShowGoldModal(false)} />}
    </div>
  )
}
