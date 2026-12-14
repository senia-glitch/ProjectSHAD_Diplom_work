import { beforeEach, describe, expect, it, vi } from 'vitest'

const api = vi.hoisted(() => ({
  loadOnboarding: vi.fn(),
  saveOnboardingProgress: vi.fn(),
  loadTutorConfigurations: vi.fn(),
  loadStudentConfigurations: vi.fn(),
  loadBoards: vi.fn(),
  loadMyPosts: vi.fn(),
  requestTesting: vi.fn(),
}))
const roster = vi.hoisted(() => ({ configurations: [] }))
vi.mock('../../logic/actions/index.js', () => api)
vi.mock('../../logic/store/index.js', () => ({ useRosterStore: () => roster }))

// Среда тестов без браузера: sessionStorage в памяти.
const memory = new Map()
vi.stubGlobal('sessionStorage', {
  getItem: (k) => (memory.has(k) ? memory.get(k) : null),
  setItem: (k, v) => memory.set(k, String(v)),
  removeItem: (k) => memory.delete(k),
  clear: () => memory.clear(),
})

const ITEM = { key: 'students.link', block: 'students', title: 'Связаться с учеником', state: null, post: '' }

async function fresh() {
  vi.resetModules()
  return (await import('./useOnboarding.js')).useOnboarding()
}

describe('useOnboarding', () => {
  beforeEach(() => {
    Object.values(api).forEach((fn) => fn.mockReset())
    roster.configurations = []
    sessionStorage.clear()
  })

  it('грузит сценарии только ученику и репетитору, один раз на пользователя', async () => {
    const o = await fresh()
    api.loadOnboarding.mockResolvedValue([ITEM])
    await o.load(1, 'admin')
    expect(api.loadOnboarding).not.toHaveBeenCalled()
    await o.load(7, 'tutor')
    await o.load(7, 'tutor')
    expect(api.loadOnboarding).toHaveBeenCalledTimes(1)
    expect(o.forBlock('students').map((i) => i.key)).toEqual(['students.link'])
  })

  it('проход переживает перезагрузку и завершается остановкой', async () => {
    let o = await fresh()
    o.start('students.link', { replay: true })
    o.goTo(2)
    o = await fresh()
    expect(o.run.value).toEqual({ key: 'students.link', step: 2, replay: true })
    o.stop()
    expect((await fresh()).run.value).toBeNull()
  })

  it('неизвестный сценарий не запускается', async () => {
    const o = await fresh()
    o.start('nope.nope')
    expect(o.run.value).toBeNull()
  })

  it('сигналы страницы считаются по имени', async () => {
    const o = await fresh()
    o.signal('students:link-sent')
    o.signal('students:link-sent')
    expect(o.signals.value['students:link-sent']).toBe(2)
  })

  it('проверки по данным: заявка и действующая связь', async () => {
    const o = await fresh()
    expect(await o.check('tutorHasLink')).toBe(false)
    roster.configurations = [{ config_id: 1, status: 'PENDING' }]
    expect(await o.check('tutorHasLink')).toBe(true)
    expect(await o.check('tutorHasActiveLink')).toBe(false)
    roster.configurations = [{ config_id: 1, status: 'ACTIVE' }]
    expect(await o.check('tutorHasActiveLink')).toBe(true)
    api.loadTutorConfigurations.mockRejectedValueOnce(new Error('сеть'))
    expect(await o.check('tutorHasActiveLink')).toBe(false)
    expect(await o.check('unknown')).toBe(false)
  })

  it('прогресс пишется на сервер и обновляет список', async () => {
    const o = await fresh()
    api.saveOnboardingProgress.mockResolvedValue([{ ...ITEM, state: 'done' }])
    await o.setState('students.link', 'done')
    expect(api.saveOnboardingProgress).toHaveBeenCalledWith('students.link', 'done')
    expect(o.byKey('students.link').state).toBe('done')
  })
})

describe('onboardingCatalog', () => {
  it('статус: пройден, выполнен по данным, скрыт, новый', async () => {
    const { guideStatus } = await import('./onboardingCatalog.js')
    expect(guideStatus({ state: 'done' }, false)).toBe('done')
    expect(guideStatus({ state: 'dismissed' }, true)).toBe('data')
    expect(guideStatus({ state: 'dismissed' }, false)).toBe('dismissed')
    expect(guideStatus({ state: null }, false)).toBe('new')
  })

  it('шаги ссылаются на существующие проверки и шаги', async () => {
    const { GUIDES, CHECKS, BLOCKS, stepIndex } = await import('./onboardingCatalog.js')
    for (const guide of Object.values(GUIDES)) {
      expect(BLOCKS[guide.block]).toBeTruthy()
      if (guide.doneCheck) expect(CHECKS[guide.doneCheck]).toBeTypeOf('function')
      for (const step of guide.steps) {
        expect(step.sel.length).toBeGreaterThan(0)
        for (const r of [step.route].flat()) expect(r).toMatch(/^\//)
        // Шаг без действия должен закрываться кнопкой, иначе на нём нельзя продвинуться.
        if (!step.until) expect(step.manual).toBe(true)
        if (step.skipIf) expect(CHECKS[step.skipIf]).toBeTypeOf('function')
        if (step.until?.check) expect(CHECKS[step.until.check]).toBeTypeOf('function')
        if (step.ifMissing) expect(stepIndex(guide, step.ifMissing)).toBeGreaterThanOrEqual(0)
      }
    }
  })

  it('шаг относится к своему адресу и вложенным страницам', async () => {
    const { onStepRoute, stepHome } = await import('./onboardingCatalog.js')
    const step = { route: ['/upcoming', '/lessons'] }
    expect(onStepRoute(step, '/upcoming')).toBe(true)
    expect(onStepRoute(step, '/lessons/12')).toBe(true)
    expect(onStepRoute(step, '/lessonsx')).toBe(false)
    expect(onStepRoute({ route: '/blog' }, '/blog/posts/3')).toBe(true)
    expect(onStepRoute({ route: '/blog' }, '/students')).toBe(false)
    expect(stepHome(step)).toBe('/upcoming')
    expect(stepHome({ route: '/boards' })).toBe('/boards')
  })

  it('предложение выбирает сценарий, который начинается на открытой странице', async () => {
    const { pickOffer } = await import('./onboardingCatalog.js')
    const open = [{ key: 'schedule.create_lesson' }, { key: 'schedule.booking_windows' }, { key: 'schedule.run_lesson' }]
    expect(pickOffer(open, '/schedule').key).toBe('schedule.create_lesson')
    expect(pickOffer(open, '/bookings').key).toBe('schedule.booking_windows')
    expect(pickOffer(open, '/lessons/7').key).toBe('schedule.run_lesson')
    expect(pickOffer(open, '/somewhere').key).toBe('schedule.create_lesson')
    expect(pickOffer([], '/schedule')).toBe(null)
  })

  it('приглашение на доску: сначала открытое окно, потом кнопка и панель', async () => {
    const { GUIDES } = await import('./onboardingCatalog.js')
    const invite = GUIDES['boards.create'].steps.find((s) => s.id === 'invite')
    expect(invite.sel[0]).toBe('#invite-dialog[open] form')
    expect(invite.sel.slice(1)).toEqual(['#invite-btn', '.board-bar'])
  })
})
