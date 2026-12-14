// Single-flight refresh: параллельные 401 должны делить один refresh-запрос.
import { describe, it, expect, beforeEach, vi } from 'vitest'
import {
  apiFetch,
  registerTokenProvider,
  registerRefreshHandler,
  registerUnauthorizedHandler,
  registerConsentRequiredHandler,
} from './client.js'

function jsonResponse(status, body) {
  return { ok: status >= 200 && status < 300, status, json: async () => body }
}

describe('apiFetch refresh single-flight', () => {
  beforeEach(() => {
    registerTokenProvider(() => 'old-token')
    registerRefreshHandler(() => Promise.resolve(null))
    registerUnauthorizedHandler(() => {})
  })

  it('параллельные 401 вызывают refresh ровно один раз', async () => {
    let refreshCalls = 0
    registerRefreshHandler(async () => {
      refreshCalls += 1
      await new Promise((r) => setTimeout(r, 10))
      return 'new-token'
    })
    globalThis.fetch = vi.fn(async (_url, init) => {
      const auth = init?.headers?.Authorization || ''
      if (auth === 'Bearer old-token') return jsonResponse(401, { error: { message: 'x' } })
      if (auth === 'Bearer new-token') return jsonResponse(200, { ok: true })
      return jsonResponse(403, {})
    })
    const results = await Promise.all([apiFetch('/a'), apiFetch('/b'), apiFetch('/c')])
    expect(refreshCalls).toBe(1)
    expect(results.every((r) => r.ok)).toBe(true)
  })

  it('провал refresh не ретраит и зовёт unauthorized-хендлер', async () => {
    let unauthorized = 0
    registerRefreshHandler(async () => null)
    registerUnauthorizedHandler(() => {
      unauthorized += 1
    })
    globalThis.fetch = vi.fn(async () => jsonResponse(401, { error: { message: 'x' } }))
    await expect(apiFetch('/a')).rejects.toMatchObject({ status: 401 })
    expect(unauthorized).toBe(1)
  })
})

describe('apiFetch: отказ без согласия на обработку ПД', () => {
  beforeEach(() => {
    registerTokenProvider(() => 'token')
    registerRefreshHandler(() => Promise.resolve(null))
    registerUnauthorizedHandler(() => {})
  })

  it('403 с кодом 4033 зовёт хендлер согласия и не разлогинивает', async () => {
    const consent = vi.fn()
    const unauthorized = vi.fn()
    registerConsentRequiredHandler(consent)
    registerUnauthorizedHandler(unauthorized)
    globalThis.fetch = vi.fn(async () => jsonResponse(403, { error: { code: 4033, message: 'Нужно согласие' } }))
    await expect(apiFetch('/a')).rejects.toMatchObject({ status: 403 })
    expect(consent).toHaveBeenCalledTimes(1)
    expect(unauthorized).not.toHaveBeenCalled()
  })

  it('обычный 403 хендлер согласия не трогает', async () => {
    const consent = vi.fn()
    registerConsentRequiredHandler(consent)
    globalThis.fetch = vi.fn(async () => jsonResponse(403, { error: { code: 3005, message: 'Access denied' } }))
    await expect(apiFetch('/a')).rejects.toMatchObject({ status: 403 })
    expect(consent).not.toHaveBeenCalled()
  })
})

describe('apiFetch: файлы и картинки', () => {
  beforeEach(() => {
    registerTokenProvider(() => 'tok')
    registerRefreshHandler(() => Promise.resolve(null))
    registerUnauthorizedHandler(() => {})
  })

  it('Blob уходит как есть со своим типом, а не JSON', async () => {
    const blob = new Blob(['png'], { type: 'image/png' })
    globalThis.fetch = vi.fn(async () => jsonResponse(201, { key: 'k1' }))
    const out = await apiFetch('/api/v1/boards/b/images', { method: 'POST', body: blob })
    const init = globalThis.fetch.mock.calls[0][1]
    expect(init.body).toBe(blob)
    expect(init.headers['Content-Type']).toBe('image/png')
    expect(init.headers.Authorization).toBe('Bearer tok')
    expect(out).toEqual({ key: 'k1' })
  })

  it('asBlob: успешный ответ — двоичный, ошибка — по-прежнему JSON', async () => {
    const blob = new Blob(['img'], { type: 'image/png' })
    globalThis.fetch = vi.fn(async () => ({ ok: true, status: 200, blob: async () => blob, json: async () => { throw new Error('not json') } }))
    expect(await apiFetch('/img', { asBlob: true })).toBe(blob)
    globalThis.fetch = vi.fn(async () => jsonResponse(404, { error: { message: 'Картинка не найдена' } }))
    await expect(apiFetch('/img', { asBlob: true })).rejects.toMatchObject({ status: 404, message: 'Картинка не найдена' })
  })
})
