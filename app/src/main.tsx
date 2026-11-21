import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'
import './styles.css'
import './styles/product-system.css'
import './components/ProjectClips.css'
import './design-system/tokens.css'
import './design-system/workspace.css'
import './design-system/restored-studio.css'
import { redesignedUI } from './design-system/redesign'

document.documentElement.dataset.studioPolish = ''
if (redesignedUI) document.documentElement.dataset.ideogenRedesign = ''

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
)
