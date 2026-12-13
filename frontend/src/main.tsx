import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { MantineProvider } from '@mantine/core'
import { App } from './App'
import { LocaleProvider } from './locale'
import { colorSchemeManager, theme } from './theme'
import '@mantine/core/styles.css'
import './styles.css'

const container = document.getElementById('root')
if (!container) {
  throw new Error('Root container missing from index.html')
}

createRoot(container).render(
  <StrictMode>
    <MantineProvider
      theme={theme}
      colorSchemeManager={colorSchemeManager}
      defaultColorScheme="light"
    >
      <LocaleProvider>
        <App />
      </LocaleProvider>
    </MantineProvider>
  </StrictMode>,
)
