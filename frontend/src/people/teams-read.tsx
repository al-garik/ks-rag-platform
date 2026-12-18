import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Button, TextInput } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { IdentityError, type Person } from '../identity/api'
import { fieldSize, textClasses } from '../shared/controls'
import type { Message } from '../shared/locale'
import { Callout, Icon } from '../shared/ui'

export function useTeamRead<T>(load: (signal: AbortSignal) => Promise<T>, verify: () => Promise<void>, revision: number, enabled: boolean) {
  const [result, setResult] = useState<{ load: typeof load; revision: number; value?: T; failure?: Message }>()
  useEffect(() => {
    if (!enabled) return
    const controller = new AbortController()
    void load(controller.signal).then((value) => {
      if (!controller.signal.aborted) setResult({ load, revision, value })
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return
      const kind = error instanceof IdentityError ? error.kind : 'unavailable'
      const denied = kind === 'unauthenticated' || kind === 'invalid'
      const failure = denied ? 'teamsDenied' : kind === 'missing' ? 'teamMissing' : kind === 'team-changed' ? 'teamChanged' : 'teamsReadFailed'
      setResult({ load, revision, failure })
      if (denied) void verify()
    })
    return () => controller.abort()
  }, [load, verify, revision, enabled])
  return { value: result?.load === load ? result.value : undefined,
    failure: result?.load === load && result.revision === revision ? result.failure : undefined,
    loading: result?.load !== load || result.revision !== revision }
}

export function useTeamPages<T>() {
  const [draft, setDraft] = useState('')
  const [search, setSearch] = useState('')
  const [history, setHistory] = useState<T[]>([])
  const [revision, setRevision] = useState(0)
  const scroll = useRef<HTMLDivElement>(null)
  function jump() { if (scroll.current) scroll.current.scrollTop = 0 }
  function submit(event: FormEvent) {
    event.preventDefault()
    setSearch(draft.trim())
    setHistory([])
    setRevision((value) => value + 1)
    jump()
  }
  return { draft, setDraft, search, cursor: history.at(-1) ?? null, revision, scroll, submit,
    prev: history.length > 0, back: () => { setHistory((value) => value.slice(0, -1)); jump() },
    next: (cursor: T) => { setHistory((value) => [...value, cursor]); jump() } }
}

export function TeamSearch({ label, pages, disabled = false, onSearch }: {
  label: Message; pages: Pick<ReturnType<typeof useTeamPages<unknown>>, 'draft' | 'setDraft' | 'submit'>; disabled?: boolean; onSearch?: () => void
}) {
  const { t } = useTranslation()
  return <form className="teams-search" onSubmit={(event) => { pages.submit(event); onSearch?.() }}>
    <TextInput classNames={textClasses} size={fieldSize} aria-label={t(label)} placeholder={t(label)} leftSection={<Icon name="search" />}
      value={pages.draft} maxLength={128} disabled={disabled} onChange={(event) => pages.setDraft(event.currentTarget.value)} />
    <Button className="button secondary inline-control" type="submit" disabled={disabled}>{t('search')}</Button>
  </form>
}

export function TeamPaging<T>({ label, pages, next, loading, beforePage }: {
  label: Message; pages: ReturnType<typeof useTeamPages<T>>; next: T | null; loading: boolean; beforePage?: () => void
}) {
  const { t } = useTranslation()
  if (!pages.prev && next === null) return null
  return <nav className="teams-pages" aria-label={t(label)}>
    <Button className="button secondary" disabled={!pages.prev || loading} onClick={() => { beforePage?.(); pages.back() }}>{t('previousPage')}</Button>
    <Button className="button secondary" disabled={next === null || loading} onClick={() => { if (next !== null) { beforePage?.(); pages.next(next) } }}>{t('nextPage')}</Button>
  </nav>
}

export function TeamReadState({ loading, failure, empty, retry }: { loading: boolean; failure?: Message; empty: Message; retry: () => void }) {
  const { t } = useTranslation()
  return failure ? <div className="teams-read-failure">
    <Callout>{t(failure)}</Callout>
    {failure !== 'teamMissing' && failure !== 'teamsDenied' && failure !== 'teamChanged' &&
      <Button className="button secondary" onClick={retry}>{t('retry')}</Button>}
  </div> : <p className="teams-empty" role="status">{t(loading ? 'teamsLoading' : empty)}</p>
}

export function PersonLabel({ person }: { person: Person }) {
  return <span className="teams-person"><bdi>{person.display_name || person.login}</bdi>{person.display_name && <small>{person.login}</small>}</span>
}

export function StateLabel({ active, children }: { active: boolean; children: ReactNode }) {
  return <span className="teams-state" data-active={active}>{children}</span>
}
