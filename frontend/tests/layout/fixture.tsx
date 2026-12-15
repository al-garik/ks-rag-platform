import { useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Group, Panel, Separator } from 'react-resizable-panels'
import { OptionalSplit } from '../../src/workbench/OptionalSplit'
import { usePanelPreference } from '../../src/workbench/geometry'
import { initializeLocale } from '../../src/shared/locale'
import '../../src/workbench/workbench.css'

const bounds = { min: 100, max: 360, initial: 240 }
let mounts = 0

function FeatureForm() {
  const [stamp] = useState(() => ++mounts)
  return <section data-form data-mount={stamp}>
    <label>Draft <input defaultValue="" /></label>
    <div data-scroll tabIndex={0} style={{ height: 75, overflow: 'auto' }}>
      {Array.from({ length: 60 }, (_, i) => <p key={i}>Technical fixture row {i}</p>)}
    </div>
  </section>
}

function Context({ name, active }: { name: string; active: boolean }) {
  const preference = usePanelPreference(`test-layout:${name}`, bounds, { key: 'test-layout:legacy', field: name })
  const [compact, compactMode] = useState(false)
  const [extra, extraPanel] = useState(false)
  return <section hidden={!active} aria-label={`Context ${name}`}>
    <button onClick={() => preference.setOpen(!preference.open)}>Toggle companion</button>
    <button onClick={() => compactMode(!compact)}>Change container</button>
    <button onClick={() => extraPanel(!extra)}>Toggle output</button>
    <div data-container style={{ width: compact ? 450 : 940, height: 380 }}>
      <OptionalSplit id={`${name}-split`} label="resizeExplorer" side="end" mode={preference.open ? 'split' : 'primary'}
        bounds={bounds} preferred={preference.width} onResize={preference.setWidth} primaryMin={340}
        primary={<Group orientation="vertical">
          <Panel key="feature" minSize={120} className="split-content">
            <Group orientation="horizontal">
              <Panel minSize={160}><FeatureForm /></Panel>
              <Separator aria-label="Resize metadata" style={{ width: 4 }} />
              <Panel minSize={120}>Feature-owned metadata</Panel>
            </Group>
          </Panel>
          {extra && <Separator key="output-split" aria-label="Resize output" style={{ height: 4 }} />}
          {extra && <Panel key="output" defaultSize={100} minSize={60}>Dynamic output</Panel>}
        </Group>}
        secondary={<aside hidden={!preference.open} data-companion style={{ height: '100%' }}><label>Notes <input /></label></aside>} />
    </div>
  </section>
}

const outerBounds = { min: 160, max: 400, initial: 200 }
const innerBounds = { min: 280, max: 600, initial: 360 }
function ResponsiveNested() {
  return <section style={{ width: 'calc(100vw - 46px)', height: 200 }}>
    <OptionalSplit id="outer-responsive" label="resizeExplorer" side="start" mode="split"
      bounds={outerBounds} preferred={400} primaryMin={600} onResize={() => {}}
      secondary={<nav>Explorer</nav>}
      primary={<OptionalSplit id="inner-responsive" label="resizeUserDetails" side="end" mode="split"
        bounds={innerBounds} preferred={600} primaryMin={300} onResize={() => {}}
        primary={<article>List</article>} secondary={<aside>Detail</aside>} />} />
  </section>
}

function Fixture() {
  const [active, activate] = useState('A')
  return <main><button onClick={() => activate('A')}>Open A</button><button onClick={() => activate('B')}>Open B</button>
    <Context name="A" active={active === 'A'} /><Context name="B" active={active === 'B'} />
    <ResponsiveNested />
  </main>
}

void initializeLocale().then(() => createRoot(document.getElementById('root')!).render(<Fixture />))
