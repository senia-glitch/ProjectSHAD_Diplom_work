// Онбординг: общее для всех страниц состояние сквозного сценария.
// Список сценариев роли (прогресс и пост владельца) грузится один раз на пользователя.
// Активный проход хранится в sessionStorage: перезагрузка и переходы его не сбрасывают.
import { computed, ref } from 'vue'
import { loadOnboarding, saveOnboardingProgress } from '../../logic/actions/index.js'
import { CHECKS, guideFor } from './onboardingCatalog.js'

const ROLES = new Set(['student', 'tutor'])
const RUN_KEY = 'shad:onboarding-run'

const items = ref([])
const loadedFor = ref(null)
const run = ref(readRun())
const signals = ref({})
const dataVersion = ref(0)

function readRun() {
  try {
    const raw = JSON.parse(sessionStorage.getItem(RUN_KEY) || 'null')
    return raw && guideFor(raw.key) ? raw : null
  } catch {
    return null
  }
}

function writeRun(value) {
  run.value = value
  try {
    if (value) sessionStorage.setItem(RUN_KEY, JSON.stringify(value))
    else sessionStorage.removeItem(RUN_KEY)
  } catch { /* приватный режим: проход живёт до перезагрузки */ }
}

export function useOnboarding() {
  async function load(userId, role, force = false) {
    if (!userId || !ROLES.has(role)) {
      items.value = []
      loadedFor.value = null
      return
    }
    if (!force && loadedFor.value === userId) return
    loadedFor.value = userId
    try {
      items.value = await loadOnboarding()
    } catch {
      loadedFor.value = null
    }
  }

  const byKey = (key) => items.value.find((i) => i.key === key) || null
  const forBlock = (block) => items.value.filter((i) => i.block === block)

  async function setState(key, state) {
    items.value = await saveOnboardingProgress(key, state)
  }

  // replay — пройти снова: шаги не пропускаются по данным, есть «Дальше».
  function start(key, { replay = false } = {}) {
    if (!guideFor(key)) return
    writeRun({ key, step: 0, replay })
  }
  function goTo(step) {
    if (run.value) writeRun({ ...run.value, step })
  }
  function stop() {
    writeRun(null)
  }

  // Страница сообщает о действии пользователя (заявка отправлена, условия сохранены).
  function signal(name) {
    signals.value = { ...signals.value, [name]: (signals.value[name] || 0) + 1 }
  }
  // Проверка по данным что-то изменила: страницы блока перечитывают данные.
  function touchData() {
    dataVersion.value += 1
  }

  async function check(name) {
    const fn = CHECKS[name]
    if (!fn) return false
    try {
      return !!(await fn())
    } catch {
      return false
    }
  }

  return {
    items: computed(() => items.value),
    run: computed(() => run.value),
    signals: computed(() => signals.value),
    dataVersion: computed(() => dataVersion.value),
    load, byKey, forBlock, setState, start, goTo, stop, signal, touchData, check,
  }
}
