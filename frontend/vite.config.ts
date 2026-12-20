import { defineConfig, type Plugin } from 'vite'
import react from '@vitejs/plugin-react'

const identityRoutes = new Set(
  ['setup', 'login', 'account', 'activity', 'logout', 'reauthenticate', 'register', 'recover', 'change-password', 'profile', 'admin/users', 'admin/teams', 'admin/teams/search', 'admin/model-services/pools', 'admin/model-services/pools/list', 'admin/model-services/endpoints', 'admin/model-services/endpoints/list'].map((route) => `/api/identity/${route}`),
)
const verificationRoute = /^\/api\/identity\/admin\/model-services\/verification\/(?:read|prepare|test|reconcile|activate|development-plan)$/
const userDetailRoute = /^\/api\/identity\/admin\/users\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/
const teamDetailRoute = /^\/api\/identity\/admin\/teams\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}(?:\/(?:members|candidates|commands\/(?:add|remove|rename|disable|enable)))?$/
const registryEditRoute = /^\/api\/identity\/admin\/model-services\/(?:pools|endpoints)\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/
const registryId = '[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}'
const modelConfigRoute = new RegExp(`^/api/identity/admin/model-services/config/(?:register|adapters/list|endpoints/${registryId}/bindings/list|models/(?:list|${registryId})|models/${registryId}/bindings(?:/(?:list|${registryId}))?)$`)
const linkRoute = /^\/api\/identity\/admin\/(?:(?:invitations|recovery)\/(?:list|history|status|issue|revoke)|recovery\/targets)$/
const singularIdentityHeaders = new Set([
  'host', 'origin', 'cookie', 'content-type', 'content-length', 'sec-fetch-site', 'x-ksrag-request', 'x-ksrag-csrf',
])

// Validate before Node coalesces headers or Vite can include a URL in proxy-error diagnostics.
function guardIdentityRequests(): Plugin {
  return {
    name: 'identity-ingress-guard',
    configureServer(server) {
      server.middlewares.use((request, response, next) => {
        const raw = request as typeof request & { url?: string; rawHeaders: string[] }
        const url = raw.url ?? ''
        let path: string
        try {
          path = decodeURIComponent(new URL(url, 'http://localhost').pathname)
        } catch {
          path = url.split('?', 1)[0]
        }
        if (path !== '/api/identity' && !path.startsWith('/api/identity/')) return next()
        const seen = new Set<string>()
        let duplicate = false
        for (let i = 0; i < raw.rawHeaders.length; i += 2) {
          const name = raw.rawHeaders[i].toLowerCase()
          if (!singularIdentityHeaders.has(name)) continue
          if (seen.has(name)) duplicate = true
          seen.add(name)
        }
        if (!duplicate && (identityRoutes.has(url) || userDetailRoute.test(url) || teamDetailRoute.test(url) || linkRoute.test(url) || registryEditRoute.test(url) || modelConfigRoute.test(url) || verificationRoute.test(url))) return next()
        response.writeHead(403, {
          'Cache-Control': 'no-store',
          'Referrer-Policy': 'no-referrer',
          'Content-Type': 'application/json',
        }).end('{"status":"invalid-request"}')
      })
    },
  }
}

export default defineConfig(({ mode }) => {
  const isTest = mode === 'test'
  const frontendPort = isTest ? 5174 : 5173
  const backendPort = isTest ? 8081 : 8080
  const pagePolicy = { 'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer' }
  return {
    plugins: [guardIdentityRequests(), react()],
    server: {
      host: '0.0.0.0',
      port: frontendPort,
      strictPort: true,
      headers: pagePolicy,
      // Do not turn the managed checkout (runtime state, corpus, test fixtures) into a static root.
      fs: { allow: ['index.html', 'frontend/src', 'node_modules', 'public'] },
      proxy: {
        '/api': {
          target: `http://127.0.0.1:${backendPort}`,
          changeOrigin: false,
        },
      },
    },
    preview: {
      host: '0.0.0.0',
      port: frontendPort,
      strictPort: true,
      headers: pagePolicy,
    },
    build: {
      outDir: 'dist',
      emptyOutDir: true,
    },
  }
})
