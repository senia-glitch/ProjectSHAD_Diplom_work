import { beforeEach, describe, expect, it, vi } from 'vitest'

const api = vi.hoisted(() => ({ loadConsentStatus: vi.fn(), acceptConsent: vi.fn(), onConsentRequired: vi.fn() }))
vi.mock('../../logic/actions/index.js', () => api)

async function fresh() {
  vi.resetModules()
  return (await import('./useConsent.js')).useConsent()
}

describe('useConsent', () => {
  beforeEach(() => {
    api.loadConsentStatus.mockReset()
    api.acceptConsent.mockReset()
    api.onConsentRequired.mockReset()
  })

  it('спрашивает статус только у ученика и репетитора и один раз на пользователя', async () => {
    const c = await fresh()
    api.loadConsentStatus.mockResolvedValue({ required: true, current_version: 2, accepted_version: 1 })
    await c.check(5, 'admin')
    expect(api.loadConsentStatus).not.toHaveBeenCalled()
    expect(c.status.value).toBeNull()
    await c.check(5, 'student')
    await c.check(5, 'student')
    expect(api.loadConsentStatus).toHaveBeenCalledTimes(1)
    expect(c.status.value.required).toBe(true)
  })

  it('согласие отправляет действующую версию и снимает требование', async () => {
    const c = await fresh()
    api.loadConsentStatus.mockResolvedValue({ required: true, current_version: 3, accepted_version: 2 })
    api.acceptConsent.mockResolvedValue({ required: false, current_version: 3, accepted_version: 3 })
    await c.check(7, 'tutor')
    await c.accept()
    expect(api.acceptConsent).toHaveBeenCalledWith(3)
    expect(c.status.value.required).toBe(false)
    expect(c.error.value).toBe('')
  })

  it('новая редакция во время чтения (409): показываем актуальную и просим снова', async () => {
    const c = await fresh()
    api.loadConsentStatus
      .mockResolvedValueOnce({ required: true, current_version: 2, accepted_version: 1 })
      .mockResolvedValueOnce({ required: true, current_version: 3, accepted_version: 1 })
    api.acceptConsent.mockRejectedValue(Object.assign(new Error('conflict'), { status: 409 }))
    await c.check(8, 'student')
    await c.accept()
    expect(c.status.value.current_version).toBe(3)
    expect(c.error.value).toMatch(/новая редакция/)
  })

  it('сбой проверки не блокирует работу', async () => {
    const c = await fresh()
    api.loadConsentStatus.mockRejectedValue(new Error('offline'))
    await c.check(9, 'student')
    expect(c.status.value).toBeNull()
  })

  it('отказ сервера «нужно согласие» (4033) перечитывает статус и открывает окно', async () => {
    const c = await fresh()
    const handler = api.onConsentRequired.mock.calls[0][0]
    api.loadConsentStatus
      .mockResolvedValueOnce({ required: false, current_version: 1, accepted_version: 1 })
      .mockResolvedValueOnce({ required: true, current_version: 2, accepted_version: 1 })
    handler() // до входа пользователя — ничего не делает
    expect(api.loadConsentStatus).not.toHaveBeenCalled()
    await c.check(10, 'tutor')
    expect(c.status.value.required).toBe(false)
    handler()
    handler() // повтор во время проверки не дублирует запрос
    await vi.waitFor(() => expect(c.status.value.required).toBe(true))
    expect(api.loadConsentStatus).toHaveBeenCalledTimes(2)
  })
})
