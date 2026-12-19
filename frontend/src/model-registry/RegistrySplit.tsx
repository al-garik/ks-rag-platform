import { useState, type ReactNode } from 'react'
import { useElementSize, useMediaQuery } from '@mantine/hooks'
import { useTranslation } from 'react-i18next'
import { IconButton } from '../shared/overlays'
import { Icon } from '../shared/ui'
import { OptionalSplit } from '../workbench/OptionalSplit'
import { usePanelPreference } from '../workbench/geometry'

const bounds = { min: 280, max: 600, initial: 360 }
const listMinimum = 300

export function useRegistryDetails(kind: 'pools' | 'endpoints' | 'models', focused: boolean, restore: () => void) {
  const preference = usePanelPreference(`ks-workbench:${kind}-detail`, bounds)
  const [closed, setClosed] = useState(false)
  const [hasDetail, setHasDetail] = useState(false)
  return {
    hasDetail, setHasDetail, open: !closed && !focused, width: preference.width, resize: preference.setWidth,
    show() { setClosed(false); restore() },
    hide() { setClosed(true) },
    reset() { preference.reset(); setClosed(false) },
  }
}

export function RegistrySplit({ id, primary, detail, name, onClose, layout }: {
  id: string; primary: ReactNode; detail: ReactNode; name?: string; onClose: () => void
  layout: ReturnType<typeof useRegistryDetails>
}) {
  const { t } = useTranslation()
  const { ref, width } = useElementSize<HTMLDivElement>()
  const narrowViewport = useMediaQuery('(max-width: 899px)', false, { getInitialValueInEffect: false })
  const narrow = narrowViewport || (width > 0 && width < listMinimum + bounds.min)
  const shown = !!detail && layout.open
  return <div ref={ref} className="registry-split">
    <OptionalSplit id={`${id}-regions`} label="registryResizeDetails" side="end" mode={!shown ? 'primary' : narrow ? 'secondary' : 'split'}
      bounds={bounds} primaryMin={listMinimum} preferred={layout.width} onResize={layout.resize}
      primary={<div className="registry-list-pane" hidden={shown && narrow}>{primary}</div>}
      secondary={<section id={id} className="registry-detail-pane" aria-label={name} hidden={!shown} tabIndex={-1}>
        <header className="panel-heading">
          {narrow ? <button className="back-to-list" type="button" onClick={onClose}><Icon name="chevronLeft" />{t('registryBack')}</button>
            : <><h2>{t('registryDetails')}</h2><IconButton icon="close" label={t('registryHideDetails')} onClick={onClose} /></>}
        </header>
        <div className="registry-detail-body">{detail}</div>
      </section>} />
  </div>
}
