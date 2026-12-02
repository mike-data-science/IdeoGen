import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { RenderOutput } from '../types'

export function ClipPoster({ output }: { output: RenderOutput }) {
  const host = useRef<HTMLSpanElement>(null)
  const [visible, setVisible] = useState(false)
  const [imageFailed, setImageFailed] = useState(false)
  const [videoFailed, setVideoFailed] = useState(false)
  const [ready, setReady] = useState(false)
  const poster = imageFailed ? undefined : api.clipPosterUrl(output)
  const videoUrl = api.originalClipUrl(output)
  useEffect(() => {
    if (poster || visible || !host.current) return
    if (typeof IntersectionObserver === 'undefined') { setVisible(true); return }
    const observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) { setVisible(true); observer.disconnect() }
    }, { rootMargin: '120px' })
    observer.observe(host.current)
    return () => observer.disconnect()
  }, [poster, visible])
  return <span ref={host} className="cz-clip-poster">
    {poster ? <img src={poster} alt="" loading="lazy" onError={() => setImageFailed(true)} /> : <>
      {visible && !videoFailed && videoUrl && <video src={videoUrl} muted playsInline preload="metadata" aria-hidden="true"
        onLoadedMetadata={event => { event.currentTarget.currentTime = Math.min(.35, output.duration / 2) }}
        onSeeked={() => setReady(true)} onError={() => setVideoFailed(true)} />}
      {(!ready || videoFailed) && <span className="cz-clip-poster-fallback">{videoFailed || !videoUrl ? 'Preview unavailable' : 'Video preview'}</span>}
    </>}
  </span>
}
