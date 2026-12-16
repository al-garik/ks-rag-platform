import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { RouterProvider } from 'react-router/dom'
import { createRouter } from './App'
import { initializeLocale } from './shared/locale'
import '@mantine/core/styles.css'
import './styles.css'
import './workbench/workbench.css'
import './people/users.css'
import './identity/identity.css'

export function mount() {
  const router = createRouter()
  void initializeLocale().then(() => {
    const container = document.getElementById('root')
    if (!container) throw new Error('Root container missing from index.html')
    createRoot(container).render(<StrictMode><RouterProvider router={router} /></StrictMode>)
  })
}
