import { Select, type SelectProps } from '@mantine/core'

export const overlayPortal = { className: 'workbench-portal' }
export const fieldSize = 'workbench'
export const textClasses = { wrapper: 'field-wrapper', input: 'field-input', label: 'field-label', required: 'field-required', description: 'field-description', error: 'field-error' }
export const passwordClasses = { ...textClasses, innerInput: 'password-inner', visibilityToggle: 'visibility-toggle' }

const selectClasses = { ...textClasses, dropdown: 'workbench-menu', option: 'workbench-option' }
const selectPopup = { portalProps: overlayPortal, zIndex: 480, transitionProps: { duration: 0 } }

export function WorkbenchSelect(props: SelectProps) {
  return <Select {...props} classNames={selectClasses} size={fieldSize} comboboxProps={selectPopup} allowDeselect={false} />
}
