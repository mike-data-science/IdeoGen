import { useEffect, useRef, useState } from 'react'
import './SourceToShorts.css'

const base = '/showcase-media/demo-motion/'
const previewClips = [
  { file: 'opening.mp4', poster: '/showcase-media/frames/interview-hook.webp', label: 'Opening' },
  { file: 'conversation.mp4', poster: '/showcase-media/frames/interview-story.webp', label: 'Conversation' },
  { file: 'payoff.mp4', poster: '/showcase-media/frames/interview-payoff.webp', label: 'Payoff' },
]

export default function SourceToShorts() {
  const section = useRef<HTMLElement>(null)
  const videos = useRef<HTMLVideoElement[]>([])
  const [visible, setVisible] = useState(false)
  const [playing, setPlaying] = useState(() => !window.matchMedia('(prefers-reduced-motion: reduce)').matches)
  const [pageVisible, setPageVisible] = useState(!document.hidden)

  useEffect(() => {
    const node = section.current
    if (!node || !('IntersectionObserver' in window)) {
      setVisible(true)
      return
    }
    const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting), { threshold: 0.2 })
    observer.observe(node)
    return () => observer.disconnect()
  }, [])

  useEffect(() => {
    const onVisibility = () => setPageVisible(!document.hidden)
    document.addEventListener('visibilitychange', onVisibility)
    return () => document.removeEventListener('visibilitychange', onVisibility)
  }, [])

  useEffect(() => {
    const active = visible && pageVisible && playing
    videos.current.forEach((video) => {
      if (active) void video.play().catch(() => undefined)
      else video.pause()
    })
  }, [visible, pageVisible, playing])

  return (
    <section ref={section} data-rights="internal_only" className={`source-to-shorts${visible ? ' is-visible' : ''}`} aria-labelledby="source-to-shorts-title">
      <div className="source-to-shorts-heading">
        <div>
          <h2 id="source-to-shorts-title">One video. Several great moments.</h2>
          <p>Explore an example recording and three short previews.</p>
        </div>
        <button type="button" className="source-to-shorts-motion-toggle" onClick={() => setPlaying((value) => !value)} aria-label={playing ? 'Pause video previews' : 'Play video previews'}>
          {playing ? 'Pause' : 'Play'} previews
        </button>
      </div>
      <div className="source-to-shorts-demo">
        <div className="source-to-shorts-source">
          <video ref={(node) => { if (node) videos.current[0] = node }} src={`${base}source.mp4`} poster="/showcase-media/frames/interview-source.webp" muted loop playsInline preload="none" aria-label="Original wide interview video preview" />
          <span>Long video</span>
        </div>
        <div className="source-to-shorts-connector" aria-hidden="true"><span /></div>
        <div className="source-to-shorts-clips">
          {previewClips.map((clip, index) => (
            <div className="source-to-shorts-clip" key={clip.file}>
              <video ref={(node) => { if (node) videos.current[index + 1] = node }} src={`${base}${clip.file}`} poster={clip.poster} muted loop playsInline preload="none" aria-label={`${clip.label} short video preview`} />
              <span>{clip.label}</span>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}
