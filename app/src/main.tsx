import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'
import './styles.css'
import './styles/product-system.css'
import './components/ProjectClips.css'
import './design-system/tokens.css'
import './design-system/workspace.css'
import './design-system/restored-studio.css'
import './styles/creative-workspace.css'
import { redesignedUI } from './design-system/redesign'
import { installDemoTransport } from './demo/transport'
import { DemoControl } from './demo/DemoControl'

installDemoTransport()

document.documentElement.dataset.studioPolish = ''
document.documentElement.dataset.creativeUi = ''
if (redesignedUI) document.documentElement.dataset.ideogenRedesign = ''

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
    <DemoControl />
  </React.StrictMode>
)
