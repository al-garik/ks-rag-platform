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
