import assert from 'node:assert/strict'
import { test } from 'node:test'
import configFactory from './vite.config.ts'

function resolve(mode) {
  return configFactory({ mode, command: 'serve', isSsrBuild: false, isPreview: false })
}

test('development mode binds fixed port 5173 and proxies to backend 8080', () => {
  const config = resolve('development')
  assert.equal(config.server.port, 5173)
  assert.equal(config.server.strictPort, true)
  assert.equal(config.server.host, '0.0.0.0')
  assert.equal(config.server.proxy['/api'].target, 'http://127.0.0.1:8080')
})

test('test mode binds fixed port 5174 and proxies to backend 8081', () => {
  const config = resolve('test')
  assert.equal(config.server.port, 5174)
  assert.equal(config.server.strictPort, true)
  assert.equal(config.server.host, '0.0.0.0')
  assert.equal(config.server.proxy['/api'].target, 'http://127.0.0.1:8081')
})

test('preview also refuses port fallback', () => {
  for (const mode of ['development', 'test']) {
    const config = resolve(mode)
    assert.equal(config.preview.strictPort, true)
    assert.equal(config.preview.port, config.server.port)
  }
})

test('identity ingress allows only exact profile and admin route shapes and singular headers', () => {
  let guard
  resolve('development').plugins[0].configureServer({ middlewares: { use: (fn) => { guard = fn } } })
  const admin = '/api/identity/admin/users'
  const profile = '/api/identity/profile'
  const detail = `${admin}/12345678-1234-1234-1234-123456789abc`
  function result(url, rawHeaders = []) {
    let status
    const response = { writeHead(code) { status = code; return this }, end() {} }
    guard({ url, rawHeaders }, response, () => { status = 'forwarded' })
    return status
  }
  const links = ['invitations', 'recovery'].flatMap((area) => ['list', 'history', 'status', 'issue', 'revoke']
    .map((command) => `/api/identity/admin/${area}/${command}`))
  const pools = '/api/identity/admin/model-services/pools'
  const pool = `${pools}/12345678-1234-1234-1234-123456789abc`
  const endpoints = '/api/identity/admin/model-services/endpoints'
  const endpoint = `${endpoints}/12345678-1234-1234-1234-123456789abc`
  const config = '/api/identity/admin/model-services/config'
  const verification = '/api/identity/admin/model-services/verification'
  const id = '12345678-1234-1234-1234-123456789abc'
  const bindings = `${config}/models/${id}/bindings`
  const configRoutes = [`${config}/endpoints/${id}/bindings/list`, `${config}/adapters/list`, `${bindings}/list`, bindings, `${bindings}/${id}`,
    `${config}/register`, `${config}/models/list`, `${config}/models/${id}`]
  for (const route of [`${verification}/read`, `${verification}/prepare`, `${verification}/test`, `${verification}/reconcile`, `${verification}/activate`, `${verification}/development-plan`, ...configRoutes, endpoints, `${endpoints}/list`, endpoint, pools, `${pools}/list`, pool, profile, admin, detail, ...links, "/api/identity/admin/recovery/targets"]) {
    assert.equal(result(route), 'forwarded')
    assert.equal(result(`${route}?do-not-forward=1`), 403)
    assert.equal(result(route, ['Cookie', 'one=synthetic', 'cookie', 'two=synthetic']), 403)
  }
  for (const route of [`${verification}/discover`, `${verification}/test%2f`, `${verification}/read/extra`, `${config}/models`, `${config}/deployments`, `${config}/deployments/list`, `${config}/adapters`, `${config}/bindings/list`, `${config}/models/test`, `${config}/models/${id}/resolve`, `${bindings}/discover`, `${bindings}/list%2f`, `${endpoints}/test`, `${endpoint}/credential`, `${endpoints}/list%2f`, `${pools}/unknown`, `${pool}/audit`, `${pools}/list%2f`, `${admin}/unknown`, `${detail}/audit`, `${links[0]}/more`, `${links[0]}%2f`, `${admin}/%31${detail.slice(admin.length + 2)}`]) {
    assert.equal(result(route), 403)
  }
})
