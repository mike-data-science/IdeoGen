import test from 'node:test'
import assert from 'node:assert/strict'
import { api } from '../src/api.ts'

test('Connect reserves user browser tab before request and handles split streamed messages', async () => {
  const originalWindow = globalThis.window
  const originalFetch = globalThis.fetch
  const popup = { opener: {}, closed: false, location: { href: '' }, close() { this.closed = true } }
  let opened = false
  globalThis.window = { open() { opened = true; return popup } }
  globalThis.fetch = async () => {
    assert.equal(opened, true)
    assert.equal(popup.opener, null)
    const encoder = new TextEncoder()
    return new Response(new ReadableStream({ start(controller) {
      controller.enqueue(encoder.encode('{"authorization_url":"https://www.instagram.com/oauth/'))
      controller.enqueue(encoder.encode('authorize?state=test"}\n'))
      controller.enqueue(encoder.encode('{"ok":true,"username":"tester"}\n'))
      controller.close()
    } }))
  }
  try {
    assert.deepEqual(await api.igConnect('app', 'secret'), { ok: true, username: 'tester' })
    assert.equal(popup.location.href, 'https://www.instagram.com/oauth/authorize?state=test')
  } finally {
    globalThis.window = originalWindow
    globalThis.fetch = originalFetch
  }
})

test('blocked approval popup stops before sending credentials', async () => {
  const originalWindow = globalThis.window
  const originalFetch = globalThis.fetch
  globalThis.window = { open() { return null } }
  globalThis.fetch = () => { throw new Error('Must not request') }
  try {
    await assert.rejects(api.igConnect('app', 'secret'), /Allow popups/)
  } finally {
    globalThis.window = originalWindow
    globalThis.fetch = originalFetch
  }
})
