import { useEffect, useState } from 'react'
import { api } from '../api'
import type { LegacyRoute } from './videoIntelligenceRoute'

export default function VideoIntelligenceLegacyRoute({ route }: { route: LegacyRoute }) {
  const [state, setState] = useState<'loading' | 'unresolved' | 'error'>('loading'), [message, setMessage] = useState('')
  const [attempt, setAttempt] = useState(0)
  const key = JSON.stringify(route)
  useEffect(() => {
    let live = true
    setState('loading')
    api.resolveLegacyIntelligence(JSON.parse(key)).then(result => {
      if (!live) return
      if (result.destination) {
        window.history.replaceState(window.history.state, '', result.destination)
        window.dispatchEvent(new PopStateEvent('popstate'))
        window.requestAnimationFrame(() => { const heading = document.querySelector<HTMLElement>('.new-main h1'); heading?.setAttribute('tabindex', '-1'); heading?.focus() })
      } else { setMessage(result.message); setState('unresolved') }
    }).catch(() => { if (live) { setMessage('Legacy records could not load. No records were changed.'); setState('error') } })
    return () => { live = false }
  }, [key, attempt])
  return <section className="vi-learning" aria-label="Legacy record navigation">
    <h1 className="pc-page-title" tabIndex={-1}>Opening Video Intelligence</h1>
    {state === 'loading' ? <p role="status">Resolving the recorded source relationship…</p> : <><p role="status">{message}</p><div className="vi-learning-actions"><a className="pc-button" href="#video-intelligence/library">Open Library</a><a className="pc-button" href="#video-intelligence/learning">Open Learning</a>{state === 'error' && <button className="pc-button" onClick={() => setAttempt(n => n + 1)}>Retry navigation</button>}</div><details><summary>Technical record context</summary><p>{route.kind || 'Unknown record'} · {route.recordId || 'No valid record ID'}</p></details></>}
  </section>
}
