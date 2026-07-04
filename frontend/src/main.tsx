import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'
import { Toaster } from 'sonner'
import { useThemeStore } from './stores/theme'
import './index.css'

function ThemedToaster() {
  const mode = useThemeStore((s) => s.mode)
  return (
    <Toaster richColors position="top-right" theme={mode === 'dark' ? 'dark' : 'light'} />
  )
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
    <ThemedToaster />
  </React.StrictMode>
)
