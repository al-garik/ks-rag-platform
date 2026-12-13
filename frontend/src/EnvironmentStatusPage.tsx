import { useEffect } from 'react'
import { Button, Group, Paper, Stack, Text, Title } from '@mantine/core'
import { useLocale, type Locale } from './locale'
import { HEALTH_DETAIL_ID, formatCheckedAt, useHealth } from './health'
import './health-status.css'

type Messages = {
  title: string
  pageTitle: string
  description: string
  checkedAt: string
  scope: string
  retry: string
}

const copy: Record<Locale, Messages> = {
  ru: {
    title: 'Проверка приложения',
    pageTitle: 'Проверка приложения — Knowledge & Research Platform',
    description: 'Проверка того, отвечает ли приложение.',
    checkedAt: 'Проверено в',
    scope: 'Проверяется только доступность приложения. База данных и общая готовность платформы не проверяются.',
    retry: 'Проверить снова',
  },
  en: {
    title: 'Application check',
    pageTitle: 'Application check — Knowledge & Research Platform',
    description: 'Check whether the application responds.',
    checkedAt: 'Checked at',
    scope: 'This check contacts the application only. It does not check the database or confirm platform readiness.',
    retry: 'Check again',
  },
}

export function EnvironmentStatusPage() {
  const { health, refresh } = useHealth()
  const { locale } = useLocale()
  const text = copy[locale]

  useEffect(() => {
    document.title = text.pageTitle
  }, [text.pageTitle])

  return (
    <section className="health-page" aria-labelledby="page-title">
      <header className="health-heading">
        <div>
          <Title id="page-title" order={1}>{text.title}</Title>
          <Text className="health-description">{text.description}</Text>
        </div>
      </header>

      <Paper
        id={HEALTH_DETAIL_ID}
        className="health-surface"
        withBorder
        radius="sm"
        p="lg"
        tabIndex={-1}
      >
        <Stack gap="md">
          <Group className="health-row" justify="flex-start" align="center" wrap="wrap">
            <div className="health-row-details">
              {health.kind === 'error' && <Text className="health-error">{health.message}</Text>}
              {health.kind !== 'loading' && (
                <Text className="health-checked-at">
                  {text.checkedAt} {formatCheckedAt(health.checkedAt, locale)}
                </Text>
              )}
            </div>
            <Button color="platform" autoContrast onClick={refresh} aria-busy={health.kind === 'loading'}>
              {text.retry}
            </Button>
          </Group>
          <Text className="health-scope">{text.scope}</Text>
        </Stack>
      </Paper>
    </section>
  )
}
