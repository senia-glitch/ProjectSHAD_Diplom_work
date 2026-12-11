// Каталог сквозных сценариев онбординга: шаги по экранам блока.
// Сервер знает те же ключи (app/scenarios/onboarding/guides.py) и хранит прогресс
// и пост владельца; шаги и подсвечиваемые элементы живут здесь, рядом с интерфейсом.
//
// Шаг: { id, route, sel: [селекторы — первый найденный], title, text, prefer,
//        until: { sel } | { signal } | { check }   — когда шаг выполнен,
//        skipIf: имя проверки   — при первом прохождении шаг уже сделан по данным,
//        ifMissing: id шага     — цель пропала (окно закрыли) — вернуться к шагу,
//        manual: true           — кнопка «Дальше»/«Готово» без действия }
// Элементы помечаются атрибутом data-onb: подсказки не зависят от вёрстки.
import { loadTutorConfigurations } from '../../logic/actions/index.js'
import { useRosterStore } from '../../logic/store/index.js'

async function tutorLinks() {
  await loadTutorConfigurations()
  return useRosterStore().configurations || []
}

// Проверки по реальным данным: шаг засчитывается, если результат уже есть.
export const CHECKS = {
  tutorHasLink: async () => (await tutorLinks()).length > 0,
  tutorHasActiveLink: async () => (await tutorLinks()).some((c) => c.status !== 'PENDING'),
}

export const BLOCK_ROUTES = {
  students: { route: '/students', title: 'Ученики' },
}

export const GUIDES = {
  'students.link': {
    block: 'students',
    doneCheck: 'tutorHasActiveLink',
    steps: [
      {
        id: 'add',
        route: '/students',
        sel: ['[data-onb="students-add"]'],
        prefer: 'bottom',
        title: 'Добавьте ученика по личному коду',
        text: 'Код ученик видит в своём профиле — попросите его прислать код. Затем нажмите «Добавить ученика».',
        until: { sel: '[data-onb="students-code"]' },
        skipIf: 'tutorHasLink',
      },
      {
        id: 'code',
        route: '/students',
        // Подсвечиваем окно целиком: подсказка встаёт рядом и не закрывает кнопки окна.
        sel: ['[data-onb="students-add-dialog"]'],
        prefer: 'right',
        title: 'Введите код и отправьте заявку',
        text: 'Код выглядит как IND-AB12CD34. После «Добавить» ученик получит заявку и уведомление.',
        until: { signal: 'students:link-sent' },
        skipIf: 'tutorHasLink',
        ifMissing: 'add',
      },
      {
        id: 'wait',
        route: '/students',
        sel: ['[data-onb="students-pending"]', '[data-onb="students-list"]'],
        prefer: 'left',
        title: 'Дождитесь ответа ученика',
        text: 'Связь заработает, когда ученик подтвердит заявку, — вам придёт уведомление. Подсказку можно закрыть: в «?» сценарий продолжится с этого шага.',
        until: { check: 'tutorHasActiveLink' },
        skipIf: 'tutorHasActiveLink',
      },
      {
        id: 'terms',
        route: '/students',
        // Пока открыта форма, подсвечена она сама — подсказка встаёт сбоку и не закрывает поля.
        sel: ['[data-onb="students-edit"]', '[data-onb="students-edit-form"]', '[data-onb="students-list"]'],
        prefer: 'left',
        title: 'Задайте условия занятий',
        text: 'Выберите ученика и нажмите «Редактировать»: ставка, скидка, ссылка на урок, самозапись — затем «Сохранить». Если ничего не менять, действуют значения из «Настроек».',
        until: { signal: 'students:terms-saved' },
        manual: true,
      },
    ],
  },
}

export function guideFor(key) {
  return GUIDES[key] || null
}

export function stepIndex(guide, id) {
  return guide ? guide.steps.findIndex((s) => s.id === id) : -1
}

// Первый подходящий видимый элемент шага.
export function findTarget(step, doc = document) {
  for (const sel of step?.sel || []) {
    const el = doc.querySelector(sel)
    if (!el) continue
    const r = el.getBoundingClientRect()
    if (r.width || r.height) return el
  }
  return null
}

// Сценарий выполнен: отмечен пройденным или результат уже есть в данных.
export function guideStatus(item, doneByData) {
  if (item?.state === 'done') return 'done'
  if (doneByData) return 'data'
  if (item?.state === 'dismissed') return 'dismissed'
  return 'new'
}
