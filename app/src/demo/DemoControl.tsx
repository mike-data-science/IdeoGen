import { isDemoMode, setDemoMode } from './transport'
import './demo.css'

export function DemoControl() {
  const active = isDemoMode()
  if (!active && !import.meta.env.DEV) return null
  return <aside className="demo-control" aria-label="Design preview mode">
    <span className={active ? 'demo-indicator' : ''} aria-hidden="true" />
    <span>{active ? 'Demo workspace · sample data' : 'Design preview'}</span>
    <button type="button" onClick={() => setDemoMode(!active)}>{active ? 'Exit demo' : 'Try sample projects'}</button>
  </aside>
}
