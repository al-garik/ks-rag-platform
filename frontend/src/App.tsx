import { ApplicationShell } from './ApplicationShell'
import { EnvironmentStatusPage } from './EnvironmentStatusPage'
import { HealthProvider } from './health'
import { HealthStatusBar } from './HealthStatusBar'

export function App() {
  return (
    <HealthProvider>
      <ApplicationShell statusBar={<HealthStatusBar />}>
        <EnvironmentStatusPage />
      </ApplicationShell>
    </HealthProvider>
  )
}
