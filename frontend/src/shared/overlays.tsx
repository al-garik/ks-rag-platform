import { createContext, useCallback, useContext, useEffect, useRef, useState, type ComponentPropsWithRef, type ReactNode } from 'react'
import { ActionIcon, Drawer, Modal, Popover, Portal, Tooltip, type DrawerProps, type ModalProps } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { Icon, type IconName } from './ui'
import type { Message } from './locale'

import { overlayPortal } from './controls'

export { overlayPortal } from './controls'
export const menuClasses = { dropdown: 'workbench-menu', item: 'menu-item', divider: 'menu-divider' }

export function WorkbenchDialog({ busy = false, ...props }: ModalProps & { busy?: boolean }) {
  const { t } = useTranslation()
  return <Modal {...props} centered portalProps={overlayPortal} zIndex={600} transitionProps={{ duration: 0 }}
    closeOnEscape={!busy} closeOnClickOutside={!busy} withCloseButton={!busy}
    closeButtonProps={{ 'aria-label': t('closeDialog') }}
    classNames={{ content: 'task-dialog', overlay: 'task-dialog-backdrop' }} />
}

export function WorkbenchDrawer({ position = 'right', size = 'min(460px, 100%)', closeLabel, ...props }: DrawerProps & { closeLabel: string }) {
  return <Drawer {...props} position={position} size={size} portalProps={overlayPortal} zIndex={400} transitionProps={{ duration: 0 }}
    closeButtonProps={{ 'aria-label': closeLabel }} classNames={{ content: 'task-drawer', overlay: 'task-dialog-backdrop' }} />
}

export function IconButton({ icon, label, className = '', tooltipDisabled, ...props }: Omit<ComponentPropsWithRef<'button'>, 'children' | 'aria-label'> & {
  icon: IconName; label: string; tooltipDisabled?: boolean
}) {
  return <Tooltip label={label} disabled={tooltipDisabled} events={{ hover: true, focus: true, touch: false }} portalProps={overlayPortal} classNames={{ tooltip: 'workbench-tooltip' }} transitionProps={{ duration: 0 }} zIndex={450}>
    <ActionIcon {...props} type="button" variant="subtle" size="workbench" className={`icon-button ${className}`} aria-label={label}><Icon name={icon} /></ActionIcon>
  </Tooltip>
}

export function Help({ label, children }: { label: string; children: ReactNode }) {
  const [opened, setOpened] = useState(false)
  const trigger = useRef<HTMLButtonElement>(null)
  const { t } = useTranslation()
  const focusClose = useCallback((node: HTMLButtonElement | null) => node?.focus({ preventScroll: true }), [])
  function close() {
    setOpened(false)
    trigger.current?.focus({ preventScroll: true })
  }
  return <Popover opened={opened} onChange={setOpened} closeOnEscape={false} trapFocus={false} returnFocus={false}
    position="bottom-end" width={280} portalProps={overlayPortal} transitionProps={{ duration: 0 }}
    zIndex={510} classNames={{ dropdown: 'workbench-help' }}>
    <Popover.Target><IconButton ref={trigger} icon="help" label={label} onClick={() => setOpened(!opened)} /></Popover.Target>
    <Popover.Dropdown aria-label={label} onKeyDownCapture={(event) => {
      // Let the browser continue its ordinary tab order from the original anchor.
      if (event.key === 'Tab') close()
      if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); close() }
    }} onBlur={(event) => {
      if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget) && event.relatedTarget !== trigger.current) setOpened(false)
    }}>
      <div className="help-heading"><strong>{label}</strong><button type="button" className="icon-button" aria-label={t('closeDialog')}
        ref={focusClose} onClick={close}><Icon name="close" /></button></div>
      <p>{children}</p>
    </Popover.Dropdown>
  </Popover>
}

type Toast = { id: number; key: Message }
const Feedback = createContext<((message: Message) => void) | null>(null)

export function FeedbackProvider({ children }: { children: ReactNode }) {
  const { t } = useTranslation()
  const [toasts, setToasts] = useState<Toast[]>([])
  const next = useRef(0)
  const timers = useRef(new Map<number, number>())
  const dismiss = useCallback((id: number) => {
    window.clearTimeout(timers.current.get(id))
    timers.current.delete(id)
    setToasts((items) => items.filter((item) => item.id !== id))
  }, [])
  const publish = useCallback((key: Message) => {
    const id = ++next.current
    // Confirmations are narrowly scoped, generic and never contain account data.
    const timer = window.setTimeout(() => dismiss(id), 7500)
    timers.current.set(id, timer)
    setToasts((items) => [...items.slice(-2), { id, key }])
  }, [dismiss])
  useEffect(() => {
    const outstanding = timers.current
    return () => { outstanding.forEach((timer) => window.clearTimeout(timer)); outstanding.clear() }
  }, [])
  const latest = toasts.at(-1)
  return <Feedback.Provider value={publish}>{children}<Portal className="workbench-portal">
    <div className="toast-stack">
      <div className="sr-only" role="status" aria-atomic="true">{latest && <span key={latest.id}>{t(latest.key)}</span>}</div>
      {toasts.map(({ id, key }) => <div key={id} className="workbench-toast">
        <Icon name="check" /><span>{t(key)}</span><IconButton label={t('dismissNotification')} icon="close" onClick={() => dismiss(id)} />
      </div>)}
    </div>
  </Portal></Feedback.Provider>
}

export function useFeedback() {
  const value = useContext(Feedback)
  if (!value) throw new Error('Workbench feedback missing')
  return value
}
