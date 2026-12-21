// R0 design experiment. Served only by Playwright interception; never a Vite entry or production route.
import { useEffect, useLayoutEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { ActionIcon, Alert, Avatar, Badge, Button, Checkbox, Drawer, Group, Menu, Modal, Notification,
  PasswordInput, Select, Stack, Switch, Table, TextInput, Tooltip } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { Brand, Icon, PreferencesProvider, useAppearance } from '../../src/shared/ui'
import { initializeLocale } from '../../src/shared/locale'
import '@mantine/core/styles.css'
import '../../src/styles.css'
import './prototype.css'
import './tasks.css'
import { TaskSpecimenProviders, useContributions } from './tasks'

const samples = [
  { name: 'Alina Moreno', username: 'amoreno', role: 'Administrator', active: true, teams: 'Platform' },
  { name: 'Daniel Park', username: 'dpark', role: 'Member', active: true, teams: 'Research' },
  { name: 'Elena Volkova', username: 'evolkova', role: 'Member', active: true, teams: 'Language Lab' },
  { name: 'Jonas Reed', username: 'jreed', role: 'Member', active: false, teams: '—' },
  { name: 'Maya Ibrahim', username: 'mibrahim', role: 'Member', active: true, teams: 'Research' },
  { name: 'Tessa Novak', username: 'tnovak', role: 'Member', active: true, teams: 'Operations' },
]
const catalogue = ['chat-standard', 'embed-multilingual', 'rerank-multilingual']
const useCopy = () => {
  const { i18n } = useTranslation()
  return (en: string, ru: string) => i18n.language === 'ru' ? ru : en
}

function PageHeader({ title, description, children }: { title: string; description: string; children?: ReactNode }) {
  const ref = useRef<HTMLHeadingElement>(null)
  useEffect(() => { ref.current?.focus({ preventScroll: true }) }, [title])
  return <header className="r0-page-header"><div><h1 ref={ref} tabIndex={-1}>{title}</h1><p>{description}</p></div>{children}</header>
}
function Status({ label, kind = 'neutral' }: { label: string; kind?: 'good' | 'neutral' | 'warning' }) {
  return <Badge className={`r0-status r0-${kind}`} variant="light" radius="sm"><span className="r0-dot" />{label}</Badge>
}
function Identity({ user }: { user: typeof samples[number] }) {
  return <span className="r0-identity"><Avatar size={32} radius="xl" color="initials" name={user.name} aria-hidden="true" />
    <span><strong>{user.name}</strong><small>@{user.username}</small></span></span>
}

function Users({ notify }: { notify: (message: string) => void }) {
  const copy = useCopy()
  const [accounts, setAccounts] = useState(samples)
  const [filter, setFilter] = useState('all')
  const [query, setQuery] = useState('')
  const [id, setId] = useState<string>()
  const [confirm, setConfirm] = useState<string>()
  const focusReturn = useRef<HTMLButtonElement | null>(null)
  const open = (username: string) => {
    focusReturn.current = document.querySelector(`[data-account="${username}"]`)
    setId(username)
  }
  const selected = accounts.find(user => user.username === id)
  const proposed = accounts.find(user => user.username === confirm)
  const restoreFocus = () => { if (!focusReturn.current?.isConnected) document.getElementById('r0-user-search')?.focus(); else focusReturn.current.focus() }
  const filtered = accounts.filter(u => `${u.name} ${u.username}`.toLowerCase().includes(query.trim().toLowerCase()) &&
    (filter === 'all' || (filter === 'active') === u.active))
  const role = (user: typeof samples[number]) => user.role === 'Member' ? copy('Member', 'Участник') : copy('Administrator', 'Администратор')
  const status = (user: typeof samples[number]) => <Status kind={user.active ? 'good' : 'neutral'} label={user.active ? copy('Active', 'Активен') : copy('Suspended', 'Приостановлен')} />
  const access = (user: typeof samples[number]) => user.active ? copy('Suspend account', 'Приостановить доступ') : copy('Restore access', 'Восстановить доступ')
  return <>
    <PageHeader title={copy('Users', 'Пользователи')} description={copy('Find accounts and manage access to this workspace.', 'Поиск учётных записей и управление доступом к рабочей области.')} />
    <section className="r0-card" aria-label={copy('Workspace accounts', 'Учётные записи рабочей области')}>
      <div className="r0-card-bar"><div><h2>{copy('Workspace accounts', 'Учётные записи')}</h2></div>
        <div className="r0-filters"><TextInput id="r0-user-search" leftSection={<Icon name="search" />} aria-label={copy('Search users', 'Поиск пользователей')}
          placeholder={copy('Name or username', 'Имя или логин')} value={query} onChange={(e) => setQuery(e.currentTarget.value)} />
          <Select aria-label={copy('Filter by status', 'Фильтр по статусу')} allowDeselect={false} value={filter} onChange={v => setFilter(v ?? 'all')}
            data={[{ value: 'all', label: copy('All statuses', 'Все статусы') }, { value: 'active', label: copy('Active', 'Активные') }, { value: 'suspended', label: copy('Suspended', 'Приостановленные') }]} />
        </div></div>
      <Table withRowBorders highlightOnHover aria-label={copy('Users', 'Пользователи')} verticalSpacing="sm" horizontalSpacing="md">
        <Table.Thead><Table.Tr><Table.Th scope="col">{copy('Account', 'Учётная запись')}</Table.Th><Table.Th scope="col" className="r0-wide-cell">{copy('Role', 'Роль')}</Table.Th>
          <Table.Th scope="col">{copy('Status', 'Статус')}</Table.Th><Table.Th scope="col" className="r0-wide-cell">{copy('Team', 'Команда')}</Table.Th>
          <Table.Th scope="col" className="r0-actions-col"><span className="r0-sr">{copy('Actions', 'Действия')}</span></Table.Th></Table.Tr></Table.Thead>
        <Table.Tbody>{filtered.map(user => <Table.Tr key={user.username}>
          <Table.Td><Button variant="subtle" className="r0-account-button" data-account={user.username} onClick={() => open(user.username)}><Identity user={user} /></Button></Table.Td>
          <Table.Td className="r0-wide-cell">{role(user)}</Table.Td><Table.Td>{status(user)}</Table.Td><Table.Td className="r0-wide-cell">{user.teams}</Table.Td>
          <Table.Td className="r0-actions-col"><Menu position="bottom-end" withinPortal returnFocus>
            <Menu.Target><ActionIcon variant="subtle" aria-label={`${copy('Actions for', 'Действия для')} ${user.name}`}><Icon name="more" /></ActionIcon></Menu.Target>
            <Menu.Dropdown><Menu.Item onClick={() => open(user.username)}>{copy('View account', 'Просмотр записи')}</Menu.Item>
              {user.role !== 'Administrator' && <Menu.Item onClick={() => { focusReturn.current = document.querySelector(`[data-account="${user.username}"]`); setConfirm(user.username) }}>{access(user)}</Menu.Item>}
            </Menu.Dropdown></Menu></Table.Td>
        </Table.Tr>)}</Table.Tbody>
      </Table>
      {!filtered.length && <div className="r0-empty" role="status"><h3>{copy('No matching accounts', 'Нет подходящих записей')}</h3><Button variant="subtle" onClick={() => { setQuery(''); setFilter('all'); document.getElementById('r0-user-search')?.focus() }}>{copy('Clear filters', 'Сбросить фильтры')}</Button></div>}
      <footer className="r0-list-foot">{copy('Showing', 'Показано')} {filtered.length} / {accounts.length}</footer>
    </section>
    <Drawer opened={!!selected} position="right" size="min(400px, 100vw)" onClose={() => setId(undefined)} onExitTransitionEnd={restoreFocus}
      title={copy('Account details', 'Сведения об учётной записи')} closeButtonProps={{ 'aria-label': copy('Close account details', 'Закрыть сведения') }}>
      {selected && <Stack gap="lg"><div className="r0-drawer-name"><Identity user={selected} />{status(selected)}</div><dl className="r0-metadata">
        <div><dt>{copy('Role', 'Роль')}</dt><dd>{role(selected)}</dd></div><div><dt>{copy('Team', 'Команда')}</dt><dd>{selected.teams}</dd></div></dl>
        {selected.role !== 'Administrator' && <Button variant="default" onClick={() => setConfirm(selected.username)}>{access(selected)}</Button>}
      </Stack>}
    </Drawer>
    <Modal opened={!!proposed} centered onClose={() => setConfirm(undefined)} title={proposed && access(proposed)}
      onExitTransitionEnd={() => { if (!selected) restoreFocus() }} closeButtonProps={{ 'aria-label': copy('Close confirmation', 'Закрыть подтверждение') }}>
      {proposed && <Stack><p><strong>{proposed.name}.</strong> {proposed.active ? copy('This ends active sessions and prevents sign-in.', 'Активные сеансы завершатся, а вход будет запрещён.') : copy('This account can sign in again.', 'Вход в учётную запись снова будет доступен.')}</p>
        <Group justify="flex-end"><Button data-autofocus variant="default" onClick={() => setConfirm(undefined)}>{copy('Cancel', 'Отмена')}</Button>
          <Button data-r0-danger={proposed.active ? '' : undefined} color={proposed.active ? 'red' : undefined} onClick={() => {
            setAccounts(current => current.map(u => u.username === confirm ? { ...u, active: !u.active } : u))
            setConfirm(undefined); notify(copy(`${proposed.name}: ${proposed.active ? 'suspended' : 'active'}`, `${proposed.name}: ${proposed.active ? 'доступ приостановлен' : 'доступ восстановлен'}`))
          }}>{proposed.active ? copy('Suspend', 'Приостановить') : copy('Restore', 'Восстановить')}</Button></Group></Stack>}
    </Modal>
  </>
}

const fresh = { label: '', url: 'http://models.example.test/v1', protocol: 'compatible', auth: 'none', key: '' }
type Service = { name: string; protocol: string; operations: string; enabled: boolean; modelIds?: string[]; activeIds?: string[] }
const existing: Service[] = [
  { name: 'Language models', protocol: 'compatible', operations: '3', enabled: true },
  { name: 'Search embeddings', protocol: 'tei', operations: '1', enabled: true },
  { name: 'Document reranking', protocol: 'tei', operations: '1', enabled: false },
]

function Services({ notify }: { notify: (message: string) => void }) {
  const copy = useCopy()
  const [services, setServices] = useState(existing)
  const [opened, setOpened] = useState(false)
  const [draft, setDraft] = useState(fresh)
  const [dialog, setDialog] = useState<'connection' | 'models'>('connection')
  const [detail, setDetail] = useState<number>()
  const afterSave = useRef<number | undefined>(undefined)
  const returnTo = useRef<HTMLElement | null>(null)
  const [result, setResult] = useState<'ready' | 'manual' | 'failure'>()
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [models, setModels] = useState<string[]>([])
  const [manual, setManual] = useState('')
  const [discard, setDiscard] = useState(false)
  const [advanced, setAdvanced] = useState(false)
  const [cap, setCap] = useState('')
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const modelHeading = useRef<HTMLHeadingElement>(null)
  const baseUrl = useRef<HTMLInputElement>(null)
  const stay = useRef<HTMLButtonElement>(null)
  const focusUrl = useRef(false)
  useLayoutEffect(() => {
    if (!opened) return
    if (discard) stay.current?.focus()
    else if (returnTo.current?.isConnected) returnTo.current.focus()
    else if (dialog === 'models') modelHeading.current?.focus()
    else if (focusUrl.current) baseUrl.current?.focus()
    if (!discard) returnTo.current = null
  }, [dialog, result, discard, opened])
  useEffect(() => () => { if (timer.current) clearTimeout(timer.current) }, [])
  function update<K extends keyof typeof fresh>(key: K, value: (typeof fresh)[K]) {
    setDraft(old => ({ ...old, [key]: value })); setResult(undefined); setModels([]); setError('')
  }
  function reset() {
    if (timer.current) clearTimeout(timer.current)
    returnTo.current = null; focusUrl.current = false
    setDraft(fresh); setDialog('connection'); setResult(undefined); setPending(false); setError(''); setModels([]); setManual(''); setDiscard(false); setAdvanced(false); setCap('')
  }
  function close() {
    if (draft.label || draft.url !== fresh.url || draft.key || draft.protocol !== fresh.protocol || draft.auth !== fresh.auth || models.length || cap || manual) {
      returnTo.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
      setDiscard(true)
    }
    else { setOpened(false); reset() }
  }
  function test(e: FormEvent) {
    e.preventDefault()
    if (pending) return
    let url: URL | undefined
    try { url = new URL(draft.url) } catch { /* local validation */ }
    if (!url || !['http:', 'https:'].includes(url.protocol) || url.username || url.password || url.search || url.hash) {
      setError(copy('Enter an HTTP or HTTPS base URL without credentials.', 'Укажите базовый адрес HTTP или HTTPS без учётных данных.')); return
    }
    if (draft.auth === 'key' && !draft.key.trim()) return
    setPending(true); setError(''); setResult(undefined)
    timer.current = setTimeout(() => {
      setPending(false)
      if (url.hostname === 'offline.example.test') { focusUrl.current = true; setResult('failure') }
      else { setResult(url.hostname === 'manual.example.test' ? 'manual' : 'ready'); setDialog('models') }
    }, 750)
  }
  const addManual = () => {
    if (!manual.trim()) return
    setModels(v => [...new Set([...v, manual.trim()])]); setManual('')
  }
  return <>
    <PageHeader title={copy('Model Services', 'Сервисы моделей')} description={copy('Connect a service, choose models and manage where workloads run.', 'Подключайте сервисы, выбирайте модели и управляйте размещением задач.')}>
      <Button leftSection={<Icon name="plus" />} onClick={() => { reset(); setOpened(true) }}>{copy('Connect service', 'Подключить сервис')}</Button>
    </PageHeader>
    <section className="r0-card" aria-label={copy('Connections', 'Подключения')}>
      <div className="r0-card-bar"><div><h2>{copy('Connections', 'Подключения')}</h2><p>{copy('Configured services and their availability for new requests.', 'Настроенные сервисы и их доступность для новых запросов.')}</p></div></div>
      <Table withRowBorders verticalSpacing="md" horizontalSpacing="md" aria-label={copy('Connections', 'Подключения')}>
        <Table.Thead><Table.Tr><Table.Th scope="col">{copy('Service', 'Сервис')}</Table.Th><Table.Th scope="col" className="r0-wide-cell">{copy('Protocol', 'Протокол')}</Table.Th>
          <Table.Th scope="col" className="r0-wide-cell">{copy('Models', 'Модели')}</Table.Th><Table.Th scope="col">{copy('Usage', 'Использование')}</Table.Th></Table.Tr></Table.Thead>
        <Table.Tbody>{services.map((service, i) => <Table.Tr key={i}><Table.Td><Button variant="subtle" className="r0-account-button" onClick={() => setDetail(i)}>{service.name}</Button></Table.Td>
          <Table.Td className="r0-wide-cell">{service.protocol === 'tei' ? 'TEI' : copy('OpenAI-compatible', 'Совместимый с OpenAI')}</Table.Td>
          <Table.Td className="r0-wide-cell">{service.operations}</Table.Td><Table.Td><Status kind={service.enabled ? 'good' : 'neutral'} label={service.enabled ? copy('Enabled', 'Включён') : copy('Disabled', 'Выключен')} /></Table.Td></Table.Tr>)}</Table.Tbody>
      </Table>
    </section>
    <Modal opened={opened} onClose={discard ? () => setDiscard(false) : close} centered size="lg"
      onExitTransitionEnd={() => { if (!opened && afterSave.current !== undefined) { setDetail(afterSave.current); afterSave.current = undefined } }}
      title={discard ? copy('Discard connection draft?', 'Отменить настройку подключения?') : copy('Connect a model service', 'Подключение сервиса моделей')}
      closeButtonProps={{ 'aria-label': copy('Close connection setup', 'Закрыть настройку подключения') }}>
      {discard && <Stack><p>{copy('The connection and selected models have not been saved.', 'Подключение и выбранные модели не сохранены.')}</p>
        <Group justify="flex-end"><Button ref={stay} variant="default" onClick={() => setDiscard(false)}>{copy('Keep editing', 'Продолжить редактирование')}</Button>
          <Button data-r0-danger="" color="red" onClick={() => { setOpened(false); reset() }}>{copy('Discard', 'Отменить настройку')}</Button></Group></Stack>}
      <div hidden={discard}>
      <ol className="r0-steps" aria-label={copy('Setup progress', 'Ход настройки')}>
        <li aria-current={dialog === 'connection' ? 'step' : undefined}><span>1</span> {copy('Connection', 'Подключение')}</li>
        <li aria-current={dialog === 'models' ? 'step' : undefined}><span>2</span> {copy('Models', 'Модели')}</li>
      </ol>
      {dialog === 'connection' ? <form onSubmit={test}>
        <Stack gap="md"><TextInput data-autofocus label={copy('Service name', 'Название сервиса')} placeholder={copy('For example, Research models', 'Например, модели исследователей')}
          required value={draft.label} onChange={e => update('label', e.currentTarget.value)} disabled={pending} />
          <div className="r0-form-grid"><Select label={copy('Protocol', 'Протокол')} data={[{ value: 'compatible', label: copy('OpenAI-compatible', 'Совместимый с OpenAI') }, { value: 'tei', label: 'Hugging Face TEI' }]}
            allowDeselect={false} value={draft.protocol} onChange={v => update('protocol', v ?? 'compatible')} disabled={pending} />
            <Select label={copy('Authentication', 'Аутентификация')} data={[{ value: 'none', label: copy('No API key', 'Без ключа API') }, { value: 'key', label: copy('API key', 'Ключ API') }]}
              allowDeselect={false} value={draft.auth} onChange={v => update('auth', v ?? 'none')} disabled={pending} /></div>
          <TextInput ref={baseUrl} label={copy('Base URL', 'Базовый URL')} required value={draft.url} onChange={e => update('url', e.currentTarget.value)} error={error || undefined} readOnly={pending}
            description={copy('The API address, including its prefix if it has one.', 'Адрес API, включая префикс, если он предусмотрен.')} />
          {draft.auth === 'key' && <PasswordInput label={copy('Example API key', 'Демонстрационный ключ API')} value={draft.key} required autoComplete="off" disabled={pending}
            description={copy('Use placeholder text only. No credentials leave this prototype.', 'Введите только демонстрационное значение. Ключи никуда не отправляются.')}
            onChange={e => update('key', e.currentTarget.value)} />}
          {result === 'failure' && <Alert color="red" role="alert" title={copy('Could not reach the service', 'Сервис недоступен')}>
            {copy('Check the base URL and try again. Your settings are still here.', 'Проверьте базовый URL и повторите попытку. Поля не сброшены.')}</Alert>}
          {pending && <p role="status">{copy('Checking connection and finding models…', 'Проверяем подключение и ищем модели…')}</p>}
          <Group className="r0-dialog-actions" justify="flex-end"><Button variant="default" onClick={close}>{copy('Cancel', 'Отмена')}</Button>
            <Button type="submit" loading={pending}>{copy('Test connection', 'Проверить подключение')}</Button></Group>
        </Stack>
      </form> : <Stack gap="md">
        <Alert className="r0-inline-success" color="teal" icon={<Icon name="check" />}>
          {result === 'manual' ? copy('Connected. This service does not provide a model catalogue.', 'Подключение установлено. У сервиса нет каталога моделей.') : copy('Connected. Select the models you want to register.', 'Подключение установлено. Выберите модели для регистрации.')}
        </Alert>
        <div><h2 ref={modelHeading} tabIndex={-1}>{copy('Choose models', 'Выберите модели')}</h2><p>{copy('New models are saved disabled. Tests are reported separately from enablement.', 'Новые модели сохраняются выключенными. Результат проверки не меняет доступность.')}</p></div>
        {result === 'ready' && <div className="r0-picker">
          <Checkbox checked={catalogue.every(id => models.includes(id))} indeterminate={catalogue.some(id => models.includes(id)) && !catalogue.every(id => models.includes(id))}
            onChange={e => {
              const checked = e.currentTarget.checked
              setModels(previous => [...previous.filter(id => !catalogue.includes(id)), ...(checked ? catalogue : [])])
            }} label={copy('Select all discovered models', 'Выбрать все обнаруженные модели')} />
          {catalogue.map(id => <Checkbox key={id} label={id} checked={models.includes(id)} onChange={e => {
            const checked = e.currentTarget.checked; setModels(v => checked ? [...v, id] : v.filter(m => m !== id))
          }} />)}
        </div>}
        {models.filter(id => !catalogue.includes(id) || result === 'manual').map(id => <Group key={id} justify="space-between"><span>{id}</span>
          <Button variant="subtle" onClick={() => setModels(v => v.filter(m => m !== id))}>{copy('Remove', 'Удалить')}</Button></Group>)}
        <Group align="flex-end" className="r0-manual"><TextInput label={copy('Add by model ID', 'Добавить по ID модели')} value={manual} onChange={e => setManual(e.currentTarget.value)}
          onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); addManual() } }} /><Button variant="default" onClick={addManual} disabled={!manual.trim()}>{copy('Add', 'Добавить')}</Button></Group>
        <Button className="r0-advanced" variant="subtle" aria-expanded={advanced} aria-controls="r0-capacity" onClick={() => setAdvanced(v => !v)}>{copy('Capacity options', 'Параметры нагрузки')}</Button>
        <div id="r0-capacity" hidden={!advanced}><TextInput label={copy('Parallel request limit', 'Лимит параллельных запросов')} inputMode="numeric" value={cap}
          description={copy('Optional. Leave blank for no endpoint limit.', 'Необязательно. Пустое поле — без ограничения сервиса.')} onChange={e => setCap(e.currentTarget.value)}
          error={cap && !/^[1-9]\d*$/.test(cap) ? copy('Enter a positive whole number.', 'Введите целое положительное число.') : undefined} /></div>
        {!models.length && <p>{copy('Select or add at least one model to continue.', 'Выберите или добавьте хотя бы одну модель.')}</p>}
        <Group className="r0-dialog-actions" justify="space-between"><Button variant="default" onClick={() => { focusUrl.current = true; setDialog('connection') }}>{copy('Back', 'Назад')}</Button>
          <Button disabled={!models.length || !!cap && !/^[1-9]\d*$/.test(cap)} onClick={() => {
            afterSave.current = services.length
            setServices(v => [...v, { name: draft.label, protocol: draft.protocol, operations: String(models.length), enabled: false,
              modelIds: models, activeIds: [] }]); setOpened(false); reset()
            notify(copy(`Saved ${draft.label}`, `Сервис ${draft.label} сохранён`))
          }}>{copy('Save service', 'Сохранить сервис')}</Button></Group>
      </Stack>}
      </div>
    </Modal>
    <Drawer opened={detail !== undefined} position="right" size="min(440px, 100vw)" onClose={() => setDetail(undefined)}
      title={detail === undefined ? undefined : services[detail]?.name} closeButtonProps={{ 'aria-label': copy('Close service details', 'Закрыть сведения о сервисе') }}>
      {detail !== undefined && <Stack><h2>{copy('Registered models', 'Зарегистрированные модели')}</h2>
        {services[detail]?.modelIds ? <><p>{copy('Enable a model to make it available for workloads. Enablement does not test the operation.', 'Включите модель, чтобы она стала доступна для задач. Это действие не проверяет её работу.')}</p>
          {services[detail].modelIds.map(id => <Group key={id} className="r0-drawer-model" justify="space-between" wrap="nowrap">
            <div><strong>{id}</strong><p>{copy('Operation not tested', 'Операция не проверена')}</p></div>
            <Switch checked={services[detail].activeIds?.includes(id) ?? false} aria-label={`${copy('Enable', 'Включить')} ${id}`}
              onChange={event => {
                const next = event.currentTarget.checked
                setServices(items => items.map((item, index) => {
                  if (index !== detail) return item
                  const activeIds = next ? [...(item.activeIds ?? []), id] : (item.activeIds ?? []).filter(value => value !== id)
                  return { ...item, activeIds, enabled: activeIds.length > 0 }
                }))
              }} />
          </Group>)}</> : <p>{copy('This example shows the service summary. Register a service to try its model controls.', 'Это пример сводки. Зарегистрируйте сервис, чтобы попробовать управление моделями.')}</p>}
      </Stack>}
    </Drawer>
  </>
}

function Prototype() {
  const { i18n } = useTranslation()
  const copy = useCopy()
  const { appearance, setAppearance } = useAppearance()
  const contributions = useContributions()
  const readPage = () => window.location.hash.slice(1) || 'services'
  const [page, setPage] = useState(readPage)
  const [opened, setOpened] = useState<string[]>([readPage()])
  const [tabs, setTabs] = useState<string[]>([])
  const work = useRef<HTMLElement>(null)
  const open = (id: string) => {
    if (id !== readPage()) history.pushState(null, '', `#${id}`)
    activate(id)
  }
  function activate(id: string) {
    setToast(''); setPage(id)
    setOpened(old => old.includes(id) ? old : [...old, id])
    if (contributions.some(entry => entry.id === id && !entry.entry)) setTabs(old => old.includes(id) ? old : [...old, id])
  }
  useEffect(() => {
    activate(readPage())
    const back = () => activate(readPage())
    window.addEventListener('popstate', back)
    return () => window.removeEventListener('popstate', back)
  }, [])
  useEffect(() => {
    work.current?.querySelector<HTMLElement>('[data-current] h1')?.focus({ preventScroll: true })
  }, [page])
  const [toast, setToast] = useState('')
  const handle = useRef<ReturnType<typeof setTimeout> | null>(null)
  const notify = (message: string) => {
    if (handle.current) clearTimeout(handle.current)
    setToast(message); handle.current = setTimeout(() => setToast(''), 3500)
  }
  useEffect(() => () => { if (handle.current) clearTimeout(handle.current) }, [])
  return <div className="r0-frame"><header className="r0-chrome"><div className="r0-brand"><Brand /><span className="r0-chrome-divider" />
    <span>{copy('Knowledge Workbench', 'Рабочая среда')}</span></div><Group gap={8} wrap="nowrap">
      <Button variant="subtle" size="xs" aria-label={copy('Switch to Russian', 'Переключить на английский')}
        onClick={() => { setToast(''); void i18n.changeLanguage(i18n.language === 'ru' ? 'en' : 'ru') }}>{i18n.language === 'ru' ? 'EN' : 'RU'}</Button>
      <Tooltip label={copy('Change theme', 'Сменить тему')} events={{ hover: true, focus: true, touch: false }}>
        <ActionIcon variant="subtle" aria-label={copy('Change theme', 'Сменить тему')} onClick={() => setAppearance(appearance === 'light' ? 'dark' : 'light')}><Icon name="star" /></ActionIcon>
      </Tooltip></Group></header>
    <nav className="r0-nav" aria-label={copy('Workspace navigation', 'Навигация рабочей среды')}>
      <span className="r0-nav-label">{copy('WORKSPACE', 'РАБОЧАЯ ОБЛАСТЬ')}</span>
      {([{ id: 'services', icon: 'server', label: copy('Model Services', 'Сервисы моделей') }, { id: 'users', icon: 'users', label: copy('Users', 'Пользователи') }] as const).map(item =>
        <Button key={item.id} variant="subtle" fullWidth leftSection={<Icon name={item.icon} />} aria-current={page === item.id ? 'page' : undefined}
          onClick={() => open(item.id)}>{item.label}</Button>)}
      {contributions.filter(item => item.entry).map(item => <Button key={item.id} variant="subtle" fullWidth leftSection={<Icon name={item.icon} />}
        aria-current={page === item.id ? 'page' : undefined} onClick={() => open(item.id)}>{item.label}</Button>)}
      <span className="r0-prototype-label">{copy('Design prototype · synthetic data', 'Прототип · демонстрационные данные')}</span>
    </nav>
    <main ref={work} className={`r0-work${contributions.some(item => item.id === page) ? ' r0-work-task' : ''}`}>
      {!!tabs.length && <nav className="r0-contexts" aria-label={copy('Open tasks', 'Открытые задачи')}>
        {tabs.map(id => <Button key={id} size="compact-md" variant={page === id ? 'light' : 'subtle'} aria-current={page === id ? 'page' : undefined}
          onClick={() => open(id)}>{contributions.find(item => item.id === id)?.label}</Button>)}
      </nav>}
      <div className="r0-measure" hidden={page !== 'services' && page !== 'users'}>
        <div hidden={page !== 'services'} data-current={page === 'services' ? '' : undefined}><Services notify={notify} /></div>
        <div hidden={page !== 'users'} data-current={page === 'users' ? '' : undefined}><Users notify={notify} /></div>
      </div>
      {contributions.filter(item => opened.includes(item.id)).map(({ id, render: View }) => <div key={id} hidden={page !== id}
        data-current={page === id ? '' : undefined}><View open={open} notify={notify} /></div>)}
    </main>
    {toast && <div className="r0-toast" role="status"><Notification icon={<Icon name="check" />} withCloseButton={false}>{toast}</Notification></div>}
  </div>
}

void initializeLocale().then(() => createRoot(document.getElementById('root')!).render(<PreferencesProvider><TaskSpecimenProviders><Prototype /></TaskSpecimenProviders></PreferencesProvider>))
