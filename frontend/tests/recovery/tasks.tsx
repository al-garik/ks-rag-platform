// R0 synthetic composition specimens. No plugin ABI, product routes, or remote effects.
import { createContext, useContext, useId, useMemo, useRef, useState, type ComponentType, type ReactNode } from 'react'
import { ActionIcon, Badge, Button, Checkbox, Drawer, Group, Menu, Select, Stack, Table, Textarea, TextInput, Timeline, Tree, useTree } from '@mantine/core'
import { useMediaQuery } from '@mantine/hooks'
import { useTranslation } from 'react-i18next'
import { OptionalSplit } from '../../src/workbench/OptionalSplit'
import { usePanelPreference } from '../../src/workbench/geometry'
import { Icon, type IconName } from '../../src/shared/ui'

export const useCopy = () => {
  const { i18n } = useTranslation()
  return (en: string, ru: string) => i18n.language === 'ru' ? ru : en
}
const documents = {
  survey: { title: ['Harbor field survey', 'Обследование гавани'], code: 'KU-018', date: '2025-03-12', entries: ['Pier 2', 'Pier 4'], note: ['The north entrance remained open. Pier 4 access was restricted during the inspection.', 'Северный вход оставался открытым. Доступ к причалу 4 был ограничен во время осмотра.'] },
  log: { title: ['Water level log', 'Журнал уровня воды'], code: 'KU-023', date: '2025-05-04', entries: ['Gauge A', 'Gauge B'], note: ['Gauge A is the reference station. The second sample was taken after calibration.', 'Датчик A — опорная станция. Второй замер выполнен после калибровки.'] },
} as const
const archive = { title: ['Harbor observations', 'Наблюдения в гавани'] } as const
type Doc = keyof typeof documents
type TaskProps = { open: (key: string) => void; notify: (message: string) => void }
const splitBounds = { min: 310, max: 530, initial: 335 }
const ComparisonDefaults = createContext<ReturnType<typeof usePanelPreference> | null>(null)

export function TaskSpecimenProviders({ children }: { children: ReactNode }) {
  const defaults = usePanelPreference('r0:geometry:comparison', splitBounds)
  return <ComparisonDefaults.Provider value={defaults}>{children}</ComparisonDefaults.Provider>
}

function Header({ title, trail, detail, actions }: { title: string; trail: string; detail: string; actions?: ReactNode }) {
  return <header className="r0-task-header"><div><div className="r0-task-trail">{trail}</div><h1 tabIndex={-1}>{title}</h1><p>{detail}</p></div>{actions}</header>
}

function PanelContent({ open, title, action, children }: { open: boolean; title: string; action?: ReactNode; children: ReactNode }) {
  return <section hidden={!open} className="r0-task-pane" aria-label={title}><div className="r0-pane-bar"><h2>{title}</h2>{action}</div>{children}</section>
}

function Compare({ doc, open }: { doc: Doc; open: TaskProps['open'] }) {
  const id = useId()
  const c = useCopy()
  const narrow = useMediaQuery('(max-width: 1050px)')
  const source = documents[doc]
  const title = c(source.title[0], source.title[1])
  const [selected, setSelected] = useState('')
  const defaults = useContext(ComparisonDefaults)!
  // New instances start at the last explicitly chosen defaults. Mounting or returning
  // never rewrites those defaults or the independent geometry of existing contexts.
  const [width, setWidth] = useState(defaults.width)
  const [paneOpen, setPaneOpen] = useState(defaults.open)
  const sourceRow = useRef<HTMLTableRowElement>(null)
  const [jumpToSource, setJumpToSource] = useState(false)
  const [face, setFace] = useState<'source' | 'derived'>('source')
  const [evidence, setEvidence] = useState(false)
  const [filter, setFilter] = useState('')
  const [note, setNote] = useState('')
  const matching = source.entries.filter(value => value.toLowerCase().includes(filter.toLowerCase()))
  const mode = narrow ? (face === 'source' ? 'primary' : 'secondary') : paneOpen ? 'split' : 'primary'
  const sourceShown = mode !== 'secondary' && !(narrow && face === 'derived')
  const derivedShown = mode !== 'primary' && !(narrow && face === 'source')
  return <section className="r0-task">
    <Header trail={`${c(...archive.title)} / ${source.code}`} title={title}
      detail={c('Compare the original with its extracted records. Selections are local to this tab.', 'Сравните оригинал с извлечёнными записями. Выбор сохраняется в этой вкладке.')}
      actions={<Group className="r0-task-actions" gap="xs">
        <Button variant="default" onClick={() => open(doc === 'survey' ? 'log' : 'survey')}>{c('Compare another unit', 'Другая единица')}</Button>
        <Button className="r0-split-toggle" variant="default" aria-pressed={paneOpen} onClick={() => { setPaneOpen(!paneOpen); defaults.setOpen(!paneOpen) }}>{c('Representation panel', 'Панель представления')}</Button>
      </Group>} />
    <div className="r0-compare-toggle"><Group role="group" aria-label={c('Comparison view', 'Вид сравнения')} gap="xs">
      <Button variant={face === 'source' ? 'light' : 'default'} aria-pressed={face === 'source'} onClick={() => setFace('source')}>{c('Source', 'Источник')}</Button>
      <Button variant={face === 'derived' ? 'light' : 'default'} aria-pressed={face === 'derived'} onClick={() => setFace('derived')}>{c('Representation', 'Представление')}</Button>
    </Group></div>
    <OptionalSplit id={id} className="r0-compare" label="resizeRepresentation" side="end" mode={mode} bounds={splitBounds} preferred={width}
      onResize={next => { setWidth(next); defaults.setWidth(next) }} primaryMin={400} primary={
      <PanelContent open={sourceShown} title={c('Original document', 'Оригинал документа')} action={<Badge variant="outline" color="gray">PDF · p. 1</Badge>}>
        <div className="r0-source-backdrop"><article className="r0-source-page" aria-label={c('Page 1', 'Страница 1')}>
          <small>{source.date} · {source.code}</small><h3>{title}</h3><p>{c(source.note[0], source.note[1])}</p>
          <Table aria-label={c('Original observations', 'Исходные наблюдения')}><Table.Thead><Table.Tr><Table.Th scope="col">{c('Location', 'Место')}</Table.Th><Table.Th scope="col" className="r0-reading">{c('Reading', 'Показание')}</Table.Th></Table.Tr></Table.Thead>
            <Table.Tbody>{source.entries.map((entry, index) => <Table.Tr key={entry} ref={selected === entry ? sourceRow : undefined} tabIndex={selected === entry ? -1 : undefined} className={selected === entry ? 'r0-evidence-mark' : ''}><Table.Td>{entry}</Table.Td><Table.Td className="r0-reading">{index ? '1.8 m' : '2.1 m'}</Table.Td></Table.Tr>)}</Table.Tbody>
          </Table><p><small>{c('Synthetic source excerpt · not a PDF viewer', 'Пример текста · не просмотрщик PDF')}</small></p>
        </article></div>
      </PanelContent>} secondary={
      <PanelContent open={derivedShown} title={c('Extracted records', 'Извлечённые записи')} action={<Badge color="gray" variant="light">v2</Badge>}>
        <Stack className="r0-pane-body" gap="sm"><TextInput label={c('Filter records', 'Фильтр записей')} value={filter} onChange={e => {
            const next = e.currentTarget.value
            setFilter(next)
            if (selected && !selected.toLowerCase().includes(next.toLowerCase())) setSelected('')
          }} />
          {!matching.length && <p role="status">{c('No records match this filter.', 'Нет записей по этому фильтру.')}</p>}
          {matching.map(value =>
            <Button key={value} variant={value === selected ? 'light' : 'default'} justify="space-between" aria-pressed={selected === value}
              rightSection={<small>{value === source.entries[0] ? '2.1 m' : '1.8 m'} · {c('Page 1', 'Стр. 1')}</small>} onClick={() => setSelected(value)}>{value}</Button>)}
          {selected && <Button variant="subtle" onClick={() => setEvidence(true)}>{c('Inspect source evidence', 'Источник записи')}: {selected}</Button>}
          <Textarea label={c('Working note', 'Рабочая заметка')} placeholder={c('Kept in this tab only', 'Только в этой вкладке')} value={note} onChange={e => setNote(e.currentTarget.value)} autosize minRows={2} />
        </Stack>
      </PanelContent>} />
    <Drawer opened={evidence} onClose={() => setEvidence(false)} position="right" size="min(430px, 100vw)" title={c('Source evidence', 'Доказательство из источника')}
      returnFocus={!jumpToSource} onExitTransitionEnd={() => {
        if (!jumpToSource) return
        sourceRow.current?.focus({ preventScroll: true })
        sourceRow.current?.scrollIntoView({ block: 'center' })
        setJumpToSource(false)
      }} closeButtonProps={{ 'aria-label': c('Close evidence', 'Закрыть доказательство') }}>
      <Stack><div className="r0-task-trail">{source.code} · v2 · p. 1</div><h3>{selected}</h3>
        <p>{c('Reading from the original table:', 'Показание из исходной таблицы:')} <strong>{source.entries[0] === selected ? '2.1 m' : '1.8 m'}</strong></p>
        <Button variant="default" onClick={() => { setFace('source'); setJumpToSource(true); setEvidence(false) }}>{c('Return to original', 'К оригиналу')}</Button></Stack>
    </Drawer>
  </section>
}

function Library({ open }: TaskProps) {
  const c = useCopy()
  const [unit, setUnit] = useState<Doc>('survey')
  const tree = useTree({ initialExpandedState: { collection: true, field: true }, initialSelectedState: ['survey'],
    onSelectedStateChange: ([value]) => { if (value === 'survey' || value === 'log') setUnit(value) },
  })
  const archiveLabel = c(...archive.title)
  const fieldLabel = c('Field records', 'Полевые записи')
  const surveyLabel = c(...documents.survey.title)
  const logLabel = c(...documents.log.title)
  // Mantine reinitializes expanded ancestors of selected nodes when `data` changes identity.
  const items = useMemo(() => [{ value: 'collection', label: archiveLabel, children: [
    { value: 'field', label: fieldLabel, children: [{ value: 'survey', label: surveyLabel }, { value: 'log', label: logLabel }] },
  ] }], [archiveLabel, fieldLabel, surveyLabel, logLabel])
  const source = documents[unit]
  return <section className="r0-task">
    <Header trail={c('Library / Collections', 'Библиотека / Коллекции')} title={c(...archive.title)} detail={c('Find a knowledge unit and open its original and recorded representations.', 'Выберите единицу знаний и откройте оригинал и её представления.')} />
    <div className="r0-library-grid">
      <section className="r0-card" aria-label={c('Collection contents', 'Содержимое коллекции')}><div className="r0-pane-bar"><h2>{c('Collection contents', 'Содержимое коллекции')}</h2></div>
        <Tree className="r0-tree" tree={tree} data={items} selectOnClick aria-label={c('Knowledge units', 'Единицы знаний')}
          allowRangeSelection={false} onKeyDown={event => {
            if (event.key !== 'Enter') return
            const value = (event.target as HTMLElement).closest<HTMLElement>('[role=treeitem]')?.dataset.value
            if (value === 'survey' || value === 'log') { event.preventDefault(); tree.select(value) }
          }}
          renderNode={({ node, level, expanded, hasChildren, elementProps }) => <div {...elementProps} className="r0-tree-node" style={{ ...elementProps.style, paddingInlineStart: 8 + (level - 1) * 18 }}>
            {hasChildren ? <span className="r0-tree-chevron" data-expanded={expanded}><Icon name="chevron" /></span> : <Icon name="book" />}{node.label}
          </div>} />
      </section>
      <section className="r0-card" aria-label={c('Unit overview', 'Обзор единицы')}><div className="r0-pane-body"><Badge variant="light" color="gray">{source.code}</Badge>
        <Group align="start" justify="space-between" wrap="nowrap" mt="sm"><h2>{c(source.title[0], source.title[1])}</h2>
          <Menu withinPortal position="bottom-end"><Menu.Target><ActionIcon variant="subtle" aria-label={`${c('Actions for', 'Действия для')} ${c(source.title[0], source.title[1])}`}><Icon name="more" /></ActionIcon></Menu.Target>
            <Menu.Dropdown><Menu.Item onClick={() => open(unit)}>{c('Open comparison', 'Открыть сравнение')}</Menu.Item><Menu.Item onClick={() => open('processor')}>{c('Open processing specimen', 'Открыть пример обработки')}</Menu.Item></Menu.Dropdown>
          </Menu></Group><p>{c(source.note[0], source.note[1])}</p>
        <dl className="r0-metadata"><div><dt>{c('Revision', 'Версия')}</dt><dd>v2 · {source.date}</dd></div><div><dt>{c('Representations', 'Представления')}</dt><dd>{c('Original PDF · Records', 'PDF · Записи')}</dd></div></dl>
        <Button mt="md" onClick={() => open(unit)}>{c('Open comparison', 'Открыть сравнение')}</Button>
      </div></section>
    </div>
  </section>
}

function Processing() {
  const c = useCopy()
  const [label, setLabel] = useState('')
  const [retain, setRetain] = useState(true)
  const [saved, setSaved] = useState<{ label: string; retain: boolean }>()
  const dirty = saved && (label.trim() !== saved.label || retain !== saved.retain)
  const [history, setHistory] = useState(false)
  return <section className="r0-task r0-process">
    <Header trail={c('Extensions / Field notes mapper', 'Расширения / Разметка наблюдений')} title={c('Configure field-note processing', 'Настройка обработки наблюдений')}
      detail={c('Prepare an extraction draft for Harbor observations. This specimen does not start jobs.', 'Подготовьте черновик извлечения наблюдений. Пример не запускает задания.')}
      actions={<Button variant="default" onClick={() => setHistory(true)}>{c('View prior activity', 'Предыдущие задания')}</Button>} />
    <form className="r0-card" onSubmit={e => { e.preventDefault(); setSaved({ label: label.trim(), retain }) }}>
      <div className="r0-pane-bar"><h2>{c('Extraction settings', 'Настройки извлечения')}</h2><Badge color="gray" variant="light">v1</Badge></div>
      <Stack className="r0-pane-body"><TextInput value={label} onChange={e => setLabel(e.currentTarget.value)} label={c('Run label', 'Название запуска')} description={c('A short name to recognize this run in activity.', 'Короткое название для поиска в списке заданий.')} required />
        <Checkbox checked={retain} onChange={e => setRetain(e.currentTarget.checked)} label={c('Include source locations with extracted records', 'Сохранять ссылки на исходные фрагменты')} />
        <Group><Button type="submit" disabled={!label.trim()}>{c('Save local draft', 'Сохранить черновик')}</Button></Group>
        <p className="r0-draft-feedback" role="status">{saved && (dirty ? c('Unsaved changes', 'Изменения не сохранены') : c('Sample draft saved locally', 'Черновик сохранён в примере'))}</p>
      </Stack>
    </form>
    <Drawer opened={history} onClose={() => setHistory(false)} title={c('Prior processing activity', 'Предыдущие задания')} position="right" size="min(430px, 100vw)"
      closeButtonProps={{ 'aria-label': c('Close activity', 'Закрыть историю') }}>
      <Stack><p className="r0-task-trail">{c('Example snapshot · no active job', 'Демонстрационные данные · нет активных заданий')}</p><Timeline active={1}>
        <Timeline.Item title={c('16 May · Source records accepted', '16 мая · Записи приняты')}>{c('12 verified · publication v2', 'Проверено 12 · публикация v2')}</Timeline.Item>
        <Timeline.Item title={c('18 May · Review required', '18 мая · Требуется проверка')}>{c('Two readings need a reviewer. Publication unchanged.', 'Два показания ждут проверки. Публикация не изменена.')}</Timeline.Item>
      </Timeline></Stack>
    </Drawer>
  </section>
}

function Agent({ open }: TaskProps) {
  const c = useCopy()
  const [basis, setBasis] = useState<string | null>('selected')
  const [decision, setDecision] = useState('')
  const [sources, setSources] = useState(false)
  const covered: Doc[] = basis === 'limited' ? ['survey'] : ['survey', 'log']
  return <section className="r0-task">
    <Header trail={c('Applications / Evidence triage', 'Приложения / Анализ доказательств')} title={c('Triage conflicting observations', 'Разбор противоречивых наблюдений')}
      detail={c('Review a working evidence matrix; nothing is written to published knowledge.', 'Рабочая матрица доказательств не изменяет опубликованные данные.')}
      actions={<Button variant="default" onClick={() => setSources(true)}>{c('Inspect authorized scope', 'Просмотр области доступа')}</Button>} />
    <div className="r0-agent-grid"><section className="r0-card"><div className="r0-pane-bar"><h2>{c('Evidence matrix', 'Матрица доказательств')}</h2><Badge variant="light" color="gray"><span role="status">{covered.length === 1 ? c('1 record', '1 запись') : c('2 records', '2 записи')}</span></Badge></div>
      <div className="r0-pane-body"><p>{c('Question: was Pier 4 accessible?', 'Вопрос: был ли доступен причал 4?')}</p>
      <Table aria-label={c('Evidence matrix', 'Матрица доказательств')}><Table.Thead><Table.Tr><Table.Th scope="col">{c('Source', 'Источник')}</Table.Th><Table.Th scope="col">{c('Observation', 'Наблюдение')}</Table.Th></Table.Tr></Table.Thead>
      <Table.Tbody>{covered.map((doc, index) => <Table.Tr key={doc}><Table.Td><Button variant="subtle" aria-label={`${c('Open source unit', 'Открыть исходную единицу')} ${documents[doc].code}`} onClick={() => open(doc)}>{documents[doc].code}</Button></Table.Td><Table.Td>{index ? c('Later entry lacks an access note', 'Нет отметки о доступе в поздней записи') : c('Restricted during inspection', 'Доступ ограничен во время осмотра')}</Table.Td></Table.Tr>)}</Table.Tbody></Table>
      </div></section>
      <section className="r0-card"><div className="r0-pane-bar"><h2>{c('Working assessment', 'Рабочая оценка')}</h2></div><Stack className="r0-pane-body">
        <Select label={c('Coverage', 'Охват')} value={basis} onChange={setBasis} allowDeselect={false} data={[{ value: 'selected', label: c('Two cited records', 'Две записи с источниками') }, { value: 'limited', label: c('Only explicit access notes', 'Только отметки о доступе') }]} />
        <Textarea label={c('Reviewer note', 'Заметка проверяющего')} description={c('Kept while you switch tasks; not saved after reload.', 'Сохраняется при смене задачи, но не после перезагрузки.')} value={decision} onChange={e => setDecision(e.currentTarget.value)} autosize minRows={3} />
      </Stack></section>
    </div>
    <Drawer opened={sources} onClose={() => setSources(false)} title={c('Authorized scope (example)', 'Область доступа (пример)')} position="right" size="min(430px, 100vw)"
      closeButtonProps={{ 'aria-label': c('Close scope', 'Закрыть область доступа') }}><p>{c(...archive.title)} · KU-018, KU-023</p><p>{c('This scope is independent of the currently open Library unit.', 'Область не зависит от единицы, выбранной в библиотеке.')}</p></Drawer>
  </section>
}

// Fixture composition root only. Feature views receive generic navigation/feedback and own all domain state.
export type Contribution = { id: string; label: string; icon: IconName; render: ComponentType<TaskProps>; entry?: boolean }
const Survey = ({ open }: TaskProps) => <Compare doc="survey" open={open} />
const Log = ({ open }: TaskProps) => <Compare doc="log" open={open} />
export function useContributions(): Contribution[] {
  const c = useCopy()
  return [
    { id: 'library', label: c('Library', 'Библиотека'), icon: 'book', render: Library, entry: true },
    { id: 'processor', label: c('Processing', 'Обработка'), icon: 'layout', render: Processing, entry: true },
    { id: 'agent', label: c('Evidence triage', 'Анализ доказательств'), icon: 'search', render: Agent, entry: true },
    { id: 'survey', label: 'KU-018', icon: 'book', render: Survey },
    { id: 'log', label: 'KU-023', icon: 'book', render: Log },
  ]
}
