// Test-only entry. All UI under test is imported from production.
import { useState } from 'react'
import { Button, Menu, PasswordInput, Stack, Table, TextInput } from '@mantine/core'
import { MemoryRouter } from 'react-router'
import { createRoot } from 'react-dom/client'
import { useTranslation } from 'react-i18next'
import { DataSurface, DataTable, ListMessage, PageHeading, RecordLabel, SectionNav, StatusBadge } from '../../src/shared/composition'
import { fieldSize, passwordClasses, textClasses, WorkbenchSelect } from '../../src/shared/controls'
import { initializeLocale } from '../../src/shared/locale'
import { Help, IconButton, menuClasses, overlayPortal, useFeedback, WorkbenchDialog, WorkbenchDrawer } from '../../src/shared/overlays'
import { Callout, Icon, LanguageSelect, PreferencesProvider, useAppearance } from '../../src/shared/ui'
import { Workbench, type NavigationGroup } from '../../src/workbench/Workbench'
import '@mantine/core/styles.css'
import '../../src/styles.css'
import '../../src/workbench/workbench.css'

const navigation: NavigationGroup[] = [{ label: 'workspaceNav', links: [
  { href: '/account', label: 'myAccount', icon: 'account', end: true },
  { href: '/directory', label: 'users', icon: 'users' },
  { href: '/services', label: 'modelServices', icon: 'server' },
] }]

const specimens = [
  { name: 'Ava Chen', login: 'achen', active: true },
  { name: 'Максим Власов', login: 'mvlasov', active: false },
] as const

function Catalogue() {
  const { t, i18n } = useTranslation()
  const copy = (en: string, ru: string) => i18n.language === 'ru' ? ru : en
  const { appearance, setAppearance } = useAppearance()
  const notify = useFeedback()
  const [detail, setDetail] = useState<(typeof specimens)[number]>()
  const [dialog, setDialog] = useState(false)
  const [mode, setMode] = useState('populated')
  const [name, setName] = useState('')
  const [invalid, setInvalid] = useState(false)
  const scenarios = ['populated', 'empty', 'loading', 'error']
  return <div className="admin-workspace"><div className="admin-inset"><div className="admin-page">
    <PageHeading title={copy('Component catalogue', 'Каталог компонентов')} icon="layout"
      description={copy('Interactive production components with synthetic examples. Nothing is sent or saved.', 'Интерактивные компоненты с демонстрационными данными. Ничего не отправляется и не сохраняется.')}
      actions={<><LanguageSelect id="catalogue-language" /><WorkbenchSelect aria-label={t('appearance')} value={appearance}
        data={[{ value: 'light', label: t('light') }, { value: 'dark', label: t('dark') }]}
        onChange={value => { if (value === 'light' || value === 'dark') setAppearance(value) }} /></>} />
    <Stack gap="lg">
      <SectionNav label={t('serviceSections')} links={[{ to: '/directory', label: t('users') }, { to: '/services', label: t('serviceConnections') }]} />
      <DataSurface title={copy('Directory states', 'Состояния списка')} tools={<WorkbenchSelect aria-label={copy('Specimen state', 'Состояние списка')}
        value={mode} onChange={value => setMode(value ?? 'populated')} data={scenarios.map((value, i) => ({ value,
          label: copy(['Populated', 'Empty', 'Loading', 'Error'][i], ['Заполнено', 'Пусто', 'Загрузка', 'Ошибка'][i]) }))} />}
        footer={<><span>{t('selfHosted')}</span><Button className="button secondary" disabled>{t('nextPage')}</Button></>}>
        {mode !== 'populated' ? <ListMessage status={mode !== 'error'}>{mode === 'loading' ? t('loadingUsers') : mode === 'empty' ? t('noUsers') : <Callout>{t('usersReadFailed')}</Callout>}</ListMessage>
          : <DataTable aria-label={t('accountsDirectory')}><Table.Thead><Table.Tr><Table.Th scope="col">{t('userColumn')}</Table.Th>
            <Table.Th scope="col">{t('accountState')}</Table.Th><Table.Th scope="col" className="row-action"><span className="sr-only">{t('actionsColumn')}</span></Table.Th></Table.Tr></Table.Thead>
            <Table.Tbody>{specimens.map(user => <Table.Tr key={user.login}><Table.Td>
              <Button variant="subtle" className="button" onClick={() => setDetail(user)}><RecordLabel title={user.name} detail={user.login} /></Button>
              </Table.Td><Table.Td><StatusBadge tone={user.active ? 'positive' : 'neutral'}>{t(user.active ? 'accountActive' : 'accountDisabled')}</StatusBadge></Table.Td>
              <Table.Td className="row-action"><Menu position="bottom-end" classNames={menuClasses} portalProps={overlayPortal} returnFocus
                transitionProps={{ duration: 0 }} withInitialFocusPlaceholder={false} menuItemTabIndex={0}>
                <Menu.Target><IconButton icon="more" label={t('userActions', { login: user.name })} /></Menu.Target>
                <Menu.Dropdown><Menu.Item onClick={() => setDetail(user)}>{t('openUserDetails')}</Menu.Item>
                  <Menu.Item onClick={() => setDialog(true)}>{t('addConnection')}</Menu.Item></Menu.Dropdown>
              </Menu></Table.Td></Table.Tr>)}</Table.Tbody></DataTable>}
      </DataSurface>
      <DataSurface title={copy('Actions and feedback', 'Действия и уведомления')}>
        <ListMessage status={false}><div className="form-actions">
          <Button className="button primary" leftSection={<Icon name="plus" />} onClick={() => setDialog(true)}>{t('addConnection')}</Button>
          <Button className="button secondary" onClick={() => notify('endpointSaved')}>{copy('Show sample notification', 'Показать пример уведомления')}</Button>
          <Help label={t('platformRoleHelp')}>{t('manageAccountHelp')}</Help>
        </div></ListMessage>
      </DataSurface>
    </Stack>
    <WorkbenchDrawer opened={!!detail} title={t('userDetails')} closeLabel={t('hideUserDetails')} onClose={() => setDetail(undefined)}>
      {detail && <Stack mt="md"><RecordLabel title={detail.name} detail={detail.login} />
        <StatusBadge tone={detail.active ? 'positive' : 'neutral'}>{t(detail.active ? 'accountActive' : 'accountDisabled')}</StatusBadge>
        <Callout kind="notice">{copy('This is a catalogue example.', 'Это пример из каталога.')}</Callout></Stack>}
    </WorkbenchDrawer>
    <WorkbenchDialog opened={dialog} title={t('addConnection')} onClose={() => { setDialog(false); setInvalid(false) }}>
      <form noValidate onSubmit={event => {
        event.preventDefault()
        if (!name.trim()) { setInvalid(true); event.currentTarget.querySelector('input')?.focus(); return }
        setDialog(false); setName(''); setInvalid(false); notify('endpointSaved')
      }}>
        <Stack>
          <TextInput data-autofocus label={t('endpointName')} required size={fieldSize} classNames={textClasses} value={name}
            error={invalid ? t('invalidPoolName') : undefined} onChange={event => { setName(event.currentTarget.value); setInvalid(false) }} />
          <PasswordInput size={fieldSize} classNames={passwordClasses} label={copy('Example key (optional)', 'Демонстрационный ключ (необязательно)')}
            visibilityToggleFocusable visibilityToggleButtonProps={{ 'aria-label': t('endpointToggleSecret') }} />
          <div className="form-actions"><Button className="button secondary" onClick={() => setDialog(false)}>{t('cancel')}</Button>
            <Button className="button primary" type="submit">{t('saveEndpoint')}</Button></div>
        </Stack>
      </form>
    </WorkbenchDialog>
  </div></div></div>
}

void initializeLocale().then(() => createRoot(document.getElementById('root')!).render(<PreferencesProvider>
  <MemoryRouter initialEntries={['/directory']}><Workbench account={{ id: 'catalogue', login: 'reviewer', role: 'admin',
    profile: { display_name: '', contact_email: null, avatar_icon: 'initials', avatar_color: 'blue' } }}
    signOut={() => { /* synthetic catalogue only */ }} profileSaving={false} activity={() => {}} navigation={navigation}><Catalogue /></Workbench></MemoryRouter>
</PreferencesProvider>))
