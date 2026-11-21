import { redesignedUI } from '../design-system/redesign'
import { useEffect, useRef, useState } from 'react'
import type { TemplateId } from './types'
import './template-motion.css'

const base = '/showcase-media/template-motion'

export function templateMotionPoster(id: TemplateId) {
  return `${base}/${id}.webp`
}

export function TemplateMotionPreview({ id, title }: { id: TemplateId; title: string }) {
  const player = useRef<HTMLVideoElement>(null)
  const [visible, setVisible] = useState(false)
  const [pageVisible, setPageVisible] = useState(!document.hidden)
  const [reduced, setReduced] = useState(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches)
  const [requested, setRequested] = useState<boolean | null>(null)
  const [playing, setPlaying] = useState(false)
  const [failed, setFailed] = useState(false)
  const allowMotion = requested ?? (!redesignedUI && !reduced)

  useEffect(() => {
    const video = player.current
    if (!video) return
    if (typeof IntersectionObserver === 'undefined') {
      setVisible(true)
      return
    }
    const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting), { threshold: .25 })
    observer.observe(video)
    return () => observer.disconnect()
  }, [])

  useEffect(() => {
    const preference = window.matchMedia('(prefers-reduced-motion: reduce)')
    const updateMotion = () => { setReduced(preference.matches); setRequested(null) }
    const updateVisibility = () => setPageVisible(!document.hidden)
    preference.addEventListener('change', updateMotion)
    document.addEventListener('visibilitychange', updateVisibility)
    return () => {
      preference.removeEventListener('change', updateMotion)
      document.removeEventListener('visibilitychange', updateVisibility)
    }
  }, [])

  useEffect(() => {
    const video = player.current
    if (!video) return
    if (visible && pageVisible && allowMotion && !failed) {
      void video.play().catch(() => undefined)
    } else {
      video.pause()
    }
  }, [allowMotion, failed, pageVisible, visible])

  return (
    <div className="template-motion">
      <video
        ref={player}
        src={`${base}/${id}.mp4`}
        poster={templateMotionPoster(id)}
        aria-label={`${title} video preview`}
        muted loop playsInline preload="none"
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
        onError={() => setFailed(true)}
      />
      {!failed && (
        <button type="button" className="template-motion-toggle"
          aria-label={playing ? 'Pause template preview' : 'Play template preview'}
          onClick={() => {
            const video = player.current
            if (!video) return
            setRequested(!playing)
            if (playing) video.pause()
            else void video.play().catch(() => undefined)
          }}>
          {playing ? 'Pause' : 'Play'}
        </button>
      )}
    </div>
  )
}
