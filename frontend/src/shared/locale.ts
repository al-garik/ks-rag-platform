import i18next from 'i18next'
import { initReactI18next } from 'react-i18next'

const en = {
  product: 'Knowledge Workbench', selfHosted: 'Self-hosted installation', language: 'Language', appearance: 'Appearance',
  light: 'Light', dark: 'Dark', account: 'Account', myAccount: 'My account', preferences: 'Preferences',
  openAccountMenu: 'Account menu', mainNav: 'Primary navigation', accountNav: 'Account navigation', skip: 'Skip to content',
  setup: 'Initial setup', setupIntro: 'Create the first administrator for this installation. A one-time proof issued by the server owner is required.',
  proof: 'Setup proof', proofReceived: 'Setup proof received from your link.', proofHelp: 'Paste the one-time proof from the server operator.',
  proofInvalid: 'Paste a valid setup proof or reopen the original setup link.', username: 'Username',
  usernameHelp: '3–64 Latin letters, digits, periods, underscores or hyphens. Start and end with a letter or digit.',
  usernameInvalid: 'Use a username in the format shown below.', password: 'Password', confirmPassword: 'Confirm password',
  togglePassword: 'Show or hide password', toggleConfirm: 'Show or hide password confirmation',
  passwordHelp: 'Use 15–128 characters. Spaces and Unicode are allowed.', passwordInvalid: 'Enter 15–128 characters within the password size limit.',
  passwordsDiffer: 'The passwords do not match.', createAdmin: 'Create administrator', creating: 'Creating administrator…',
  setupOnce: 'Setup closes permanently after the first administrator is created.', setupDone: 'Administrator created',
  setupNext: 'Sign in with the username and password you just chose.', setupRejected: 'Setup could not be completed. Verify the input and ask the server operator to check the proof.',
  setupUnconfirmed: 'Creation was not confirmed. Ask the server operator to check this operation before retrying or replacing the proof.',
  resumeSetup: 'Resume only if the operator confirms no commit', receiptUnavailable: 'Allow session storage in this browser before submitting initial setup.',
  sessionNotEstablished: 'Sign-in was accepted, but this browser did not establish a session. Check that cookies are allowed at this address.',
  operation: 'Setup operation ID', returnToSignIn: 'Back to sign-in',
  signIn: 'Sign in', signingIn: 'Signing in…', signInIntro: 'Use your Workbench username and password.',
  signInHelp: 'Need access? Contact your administrator.', credentialsRejected: 'The username or password was not accepted.',
  invalidRequest: 'The request could not be accepted. Reopen this installation at its configured address and try again.',
  throttled: 'Too many requests. Try again in {{seconds}} s.',
  unavailable: 'Can’t reach the identity service', unavailableBody: 'Current access could not be verified. Check your connection and the installation address, then try again.',
  requestUnavailable: 'The service did not confirm the request. Check the connection and try again.',
  checking: 'Checking session…', retry: 'Try again', signOut: 'Sign out', signingOut: 'Signing out…',
  signedIn: 'Signed in', signedOut: 'You signed out of this browser session.', sessionEnded: 'Your session ended. Sign in again to continue.',
  logoutUnconfirmed: 'Sign-out was not confirmed', logoutHelp: 'Check the session before trying again. Closing this page does not revoke a session.',
  accountIntro: 'View your account details and manage this browser session.', details: 'Account details', role: 'Platform role',
  adminRole: 'Administrator', userRole: 'User', session: 'Current browser session', sessionHelp: 'Sign out to end this session. Other browser sessions are not affected.',
  prefsIntro: 'Choose how the Workbench looks and reads in this browser.', localPreferences: 'These preferences are saved in this browser only.',
  languageHelp: 'Language used for labels and messages.', themeHelp: 'Color scheme used throughout the Workbench.',
  development: 'Development preview', isolated: 'Isolated test', notFound: 'Page not found', notFoundHelp: 'This address does not point to a Workbench page.',
  routeError: 'The page could not be opened', reload: 'Reload page',
} as const

const ru: Record<keyof typeof en, string> = {
  product: 'Панель знаний', selfHosted: 'Локальная установка', language: 'Язык', appearance: 'Оформление',
  light: 'Светлое', dark: 'Тёмное', account: 'Учётная запись', myAccount: 'Моя учётная запись', preferences: 'Настройки интерфейса',
  openAccountMenu: 'Меню учётной записи', mainNav: 'Основная навигация', accountNav: 'Разделы учётной записи', skip: 'Перейти к содержимому',
  setup: 'Первоначальная настройка', setupIntro: 'Создайте первого администратора этой установки. Для этого нужен одноразовый код от владельца сервера.',
  proof: 'Одноразовый код', proofReceived: 'Одноразовый код получен из ссылки.', proofHelp: 'Вставьте одноразовый код, полученный от владельца сервера.',
  proofInvalid: 'Вставьте действительный код или снова откройте исходную ссылку.', username: 'Имя пользователя',
  usernameHelp: 'От 3 до 64 латинских букв, цифр, точек, подчёркиваний или дефисов. Начните и закончите буквой или цифрой.',
  usernameInvalid: 'Введите имя пользователя в указанном ниже формате.', password: 'Пароль', confirmPassword: 'Повторите пароль',
  togglePassword: 'Показать или скрыть пароль', toggleConfirm: 'Показать или скрыть повтор пароля',
  passwordHelp: 'От 15 до 128 символов. Можно использовать пробелы и символы Юникода.', passwordInvalid: 'Введите от 15 до 128 символов с учётом ограничения на размер пароля.',
  passwordsDiffer: 'Пароли не совпадают.', createAdmin: 'Создать администратора', creating: 'Создаём администратора…',
  setupOnce: 'После создания первого администратора первоначальная настройка станет недоступна.', setupDone: 'Администратор создан',
  setupNext: 'Войдите с именем пользователя и паролем, которые вы только что задали.', setupRejected: 'Не удалось завершить настройку. Проверьте введённые данные и попросите владельца сервера проверить код.',
  setupUnconfirmed: 'Создание не подтверждено. Попросите владельца сервера проверить операцию, прежде чем повторять попытку или заменять код.',
  resumeSetup: 'Продолжить, если владелец подтвердил, что операция не завершилась', receiptUnavailable: 'Разрешите хранилище сеанса в браузере перед отправкой формы настройки.',
  sessionNotEstablished: 'Данные входа приняты, но браузер не установил сеанс. Проверьте, разрешены ли файлы cookie для этого адреса.',
  operation: 'Идентификатор операции настройки', returnToSignIn: 'Вернуться ко входу',
  signIn: 'Вход', signingIn: 'Выполняем вход…', signInIntro: 'Введите имя пользователя и пароль.', signInHelp: 'Нужен доступ? Обратитесь к администратору.',
  credentialsRejected: 'Неверное имя пользователя или пароль.', invalidRequest: 'Запрос не принят. Откройте приложение по настроенному адресу и повторите попытку.',
  throttled: 'Слишком много запросов. Повторите попытку через {{seconds}} с.',
  unavailable: 'Служба входа недоступна', unavailableBody: 'Не удалось проверить доступ. Проверьте соединение и адрес приложения и повторите попытку.',
  requestUnavailable: 'Служба не подтвердила запрос. Проверьте соединение и повторите попытку.',
  checking: 'Проверяем сеанс…', retry: 'Повторить попытку', signOut: 'Выйти', signingOut: 'Завершаем сеанс…',
  signedIn: 'Вход выполнен', signedOut: 'Вы вышли из учётной записи в этом браузере.', sessionEnded: 'Сеанс завершён. Войдите снова, чтобы продолжить.',
  logoutUnconfirmed: 'Выход не подтверждён', logoutHelp: 'Проверьте сеанс перед повторной попыткой. Закрытие страницы не завершает сеанс на сервере.',
  accountIntro: 'Просматривайте данные учётной записи и управляйте сеансом в этом браузере.', details: 'Данные учётной записи', role: 'Роль на платформе',
  adminRole: 'Администратор', userRole: 'Пользователь', session: 'Текущий сеанс браузера', sessionHelp: 'Выйдите, чтобы завершить этот сеанс. Остальные сеансы продолжат работу.',
  prefsIntro: 'Настройте язык и оформление панели знаний в этом браузере.', localPreferences: 'Настройки сохраняются только в этом браузере.',
  languageHelp: 'Язык надписей и сообщений.', themeHelp: 'Цветовая схема панели знаний.',
  development: 'Среда разработки', isolated: 'Изолированный тест', notFound: 'Страница не найдена', notFoundHelp: 'По этому адресу нет страницы панели знаний.',
  routeError: 'Не удалось открыть страницу', reload: 'Перезагрузить страницу',
}

export type Message = keyof typeof en
export type Language = 'en' | 'ru'
export function readPreference(key: 'language' | 'appearance') {
  try { return localStorage.getItem('ks-workbench:' + key) } catch { return null }
}
export function savePreference(key: 'language' | 'appearance', value: string) {
  try { localStorage.setItem('ks-workbench:' + key, value) } catch { /* usable without storage */ }
}
export async function initializeLocale() {
  const saved = readPreference('language')
  await i18next.use(initReactI18next).init({
    lng: saved === 'ru' || saved === 'en' ? saved : navigator.language.toLowerCase().startsWith('ru') ? 'ru' : 'en',
    fallbackLng: 'en', resources: { en: { translation: en }, ru: { translation: ru } },
    interpolation: { escapeValue: false },
  })
}
