import { describe, it, expect, vi, beforeEach } from 'vitest'
import { translateErrorMessage, describeValidationErrors } from './errors.js'
import { apiFetch, registerTokenProvider, registerRefreshHandler, registerUnauthorizedHandler } from './client.js'

describe('translateErrorMessage', () => {
  it('переводит известные сообщения backend', () => {
    expect(translateErrorMessage(401, 'Invalid username or password')).toBe('Неверный логин или пароль')
    expect(translateErrorMessage(404, 'User with this personal number not found')).toBe(
      'Пользователь с таким личным кодом не найден',
    )
  })

  it('переводит сообщения с параметрами', () => {
    expect(translateErrorMessage(400, 'Lesson must be booked at least 24h in advance')).toBe(
      'Записаться можно не позднее чем за 24 ч до начала',
    )
    expect(translateErrorMessage(409, 'Configuration for student 6 and tutor 5 already exists')).toBe(
      'Ученик уже связан с этим репетитором',
    )
  })

  it('без текста и для недоступного сервера даёт понятную формулировку', () => {
    expect(translateErrorMessage(502, '')).toBe('Сервер временно недоступен. Попробуйте позже')
    expect(translateErrorMessage(503, 'upstream error')).toBe('Сервер временно недоступен. Попробуйте позже')
    expect(translateErrorMessage(0, undefined)).toBe('Нет соединения с сервером. Проверьте подключение')
    expect(translateErrorMessage(418, null)).toBe('Не удалось выполнить запрос (код 418)')
  })

  it('неизвестное сообщение оставляет как есть', () => {
    expect(translateErrorMessage(400, 'Something new')).toBe('Something new')
  })
})

describe('apiFetch: русские сообщения ошибок', () => {
  beforeEach(() => {
    registerTokenProvider(() => null)
    registerRefreshHandler(() => Promise.resolve(null))
    registerUnauthorizedHandler(() => {})
  })

  it('HTTP-ошибка получает перевод, исходный payload сохраняется', async () => {
    const payload = { error: { message: 'Invalid username or password' } }
    globalThis.fetch = vi.fn(async () => ({ ok: false, status: 401, json: async () => payload }))
    await expect(apiFetch('/x', { auth: false })).rejects.toMatchObject({
      status: 401,
      message: 'Неверный логин или пароль',
      payload,
    })
  })

  it('502 без тела не показывает технический текст', async () => {
    globalThis.fetch = vi.fn(async () => ({
      ok: false,
      status: 502,
      json: async () => {
        throw new SyntaxError('no json')
      },
    }))
    await expect(apiFetch('/x', { auth: false })).rejects.toMatchObject({
      status: 502,
      message: 'Сервер временно недоступен. Попробуйте позже',
    })
  })

  it('сетевой сбой fetch превращается в ApiError со status 0', async () => {
    globalThis.fetch = vi.fn(async () => {
      throw new TypeError('Failed to fetch')
    })
    await expect(apiFetch('/x', { auth: false })).rejects.toMatchObject({
      status: 0,
      message: 'Нет соединения с сервером. Проверьте подключение',
    })
  })
})

describe('ошибки расписания на русском', () => {
  it('дедлайны отмены и записи', async () => {
    const { translateErrorMessage } = await import('./errors.js')
    expect(translateErrorMessage(422, 'Cancellation deadline passed for student 5 (24h before lesson)'))
      .toBe('Срок отмены прошёл: отменить можно не позже чем за 24 ч до начала. Обратитесь к репетитору')
    expect(translateErrorMessage(422, 'Lesson must be booked at least 24h in advance'))
      .toBe('Записаться можно не позднее чем за 24 ч до начала')
    expect(translateErrorMessage(409, 'Time is already taken by another lesson')).toBe('Это время уже занято другим уроком')
  })
})

describe('ошибки проверки 422', () => {
  const discount = { type: 'less_than_equal', loc: ['body', 'discount'], msg: 'Input should be less than or equal to 100', ctx: { le: 100 } }

  it('называет поле и нарушенное правило по-русски', () => {
    expect(describeValidationErrors([discount])).toBe('Проверьте поля: скидка — не больше 100')
    expect(describeValidationErrors([{ type: 'string_too_short', loc: ['body', 'new_password'], ctx: { min_length: 8 } }]))
      .toBe('Проверьте поля: новый пароль — не короче 8 символов')
    expect(describeValidationErrors([{ type: 'value_error', loc: ['body', 'start_time'], msg: 'Value error, start_time must be less than end_time' }]))
      .toBe('Проверьте поля: начало — Начало должно быть раньше окончания')
    expect(describeValidationErrors(null)).toBe('')
  })

  it('apiFetch: 422 даёт текст по полям и список полей для подсветки', async () => {
    registerTokenProvider(() => null)
    const payload = { error: { message: 'Validation failed', details: [discount] } }
    globalThis.fetch = vi.fn(async () => ({ ok: false, status: 422, json: async () => payload }))
    await expect(apiFetch('/x', { auth: false })).rejects.toMatchObject({
      status: 422,
      message: 'Проверьте поля: скидка — не больше 100',
      fields: ['discount'],
    })
  })

  it('доменная 422 без details переводится как раньше', async () => {
    globalThis.fetch = vi.fn(async () => ({ ok: false, status: 422, json: async () => ({ error: { message: 'Invalid current password' } }) }))
    await expect(apiFetch('/x', { auth: false })).rejects.toMatchObject({ message: 'Текущий пароль указан неверно', fields: [] })
  })
})
