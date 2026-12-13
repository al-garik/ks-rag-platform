import { createTheme, localStorageColorSchemeManager } from '@mantine/core'

export const theme = createTheme({
  fontFamily: 'system-ui, -apple-system, "Segoe UI", sans-serif',
  headings: { fontFamily: 'system-ui, -apple-system, "Segoe UI", sans-serif' },
  defaultRadius: 'sm',
  autoContrast: true,
  primaryColor: 'platform',
  primaryShade: { light: 6, dark: 4 },
  colors: {
    platform: [
      '#ecf3ff',
      '#d9e7ff',
      '#c2d8ff',
      '#a6c8ff',
      '#8ab4f8',
      '#628fda',
      '#2459a6',
      '#1f4d91',
      '#19427d',
      '#123765',
    ],
  },
})

export const colorSchemeManager = localStorageColorSchemeManager({ key: 'ks-rag-color-scheme' })
