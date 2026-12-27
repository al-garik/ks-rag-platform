import { Button, Checkbox, createTheme, defaultVariantColorsResolver, type CSSVariablesResolver } from '@mantine/core'

export const workbenchTheme = createTheme({
  focusRing: 'auto',
  fontFamily: 'var(--ui-font)', defaultRadius: 'var(--control-radius)',
  fontSizes: { sm: 'var(--body-size)', xs: 'var(--caption-size)' },
  spacing: { xs: 'var(--sp-2)', sm: 'var(--sp-3)', md: 'var(--sp-4)', lg: 'var(--sp-6)', xl: 'var(--sp-8)' },
  variantColorResolver: (input) => {
    const colors = defaultVariantColorsResolver(input)
    if ((input.color ?? input.theme.primaryColor) === input.theme.primaryColor) {
      if (input.variant === 'filled' || !input.variant) return {
        ...colors, background: 'var(--primary)', hover: 'var(--primary-hover)', color: 'var(--primary-text)', hoverColor: 'var(--primary-text)',
      }
      if (input.variant === 'subtle' || input.variant === 'light') return {
        ...colors, color: 'var(--action)', hover: 'var(--hover)',
        ...(input.variant === 'light' ? { background: 'var(--selection)' } : {}),
      }
    }
    return colors
  },
  components: {
    Button: Button.extend({ defaultProps: { size: 'sm' } }),
    Checkbox: Checkbox.extend({ vars: () => ({ root: { '--checkbox-color': 'var(--primary)', '--checkbox-icon-color': 'var(--primary-text)' } }) }),
  },
})

export const workbenchVariables: CSSVariablesResolver = () => ({
  variables: {
    '--mantine-color-body': 'var(--surface)', '--mantine-color-text': 'var(--text)',
    '--mantine-color-default': 'var(--surface)', '--mantine-color-default-hover': 'var(--hover)',
    '--mantine-color-default-color': 'var(--text)', '--mantine-color-default-border': 'var(--control-border)',
    '--mantine-primary-color-filled': 'var(--primary)', '--mantine-primary-color-filled-hover': 'var(--primary-hover)',
    '--mantine-primary-color-contrast': 'var(--primary-text)', '--mantine-primary-color-light-color': 'var(--action)',
    '--mantine-color-anchor': 'var(--action)', '--mantine-color-placeholder': 'var(--muted)', '--mantine-color-dimmed': 'var(--muted)',
    '--mantine-color-error': 'var(--error)', '--mantine-color-disabled': 'var(--hover)', '--mantine-color-disabled-color': 'var(--muted)',
  },
  light: {}, dark: {},
})
