// Дорожки дорожной карты ученика: порядок колонок, подписи и цвет индикатора.
export const ROADMAP_LANES = [
  { value: 'inbox', label: 'Входящие', hint: 'Не распределено', color: 'var(--muted)' },
  { value: 'planned', label: 'В планах', hint: 'Запланировано', color: 'var(--accent)' },
  { value: 'progress', label: 'В работе', hint: 'В процессе', color: 'var(--amber)' },
  { value: 'done', label: 'Пройдено', hint: 'Выполнено', color: 'var(--ok)' },
]

export const ROADMAP_TEXT_MAX = 20000

// Плашка статуса урока на карточке: цвет pill-* и короткая подпись.
export const ROADMAP_LESSON_PILLS = {
  PENDING: { pill: 'amber', label: 'ждёт подтверждения' },
  SCHEDULED: { pill: 'blue', label: 'запланирован' },
  ONGOING: { pill: 'amber', label: 'идёт сейчас' },
  FINISHED: { pill: 'green', label: 'проведён' },
  CANCELLED: { pill: 'red', label: 'отменён' },
  NO_SHOW: { pill: 'red', label: 'неявка' },
  REJECTED: { pill: 'red', label: 'отклонён' },
  SYSTEM_FINISHED: { pill: 'gray', label: 'закрыт системой' },
  STUDENT_CANCELLED: { pill: 'red', label: 'запись отменена' },
}

export const HOMEWORK_NOTE_MAX = 2000

// Плашка состояния домашнего задания.
export const HOMEWORK_PILLS = {
  done: { pill: 'green', label: 'выполнено' },
  overdue: { pill: 'red', label: 'просрочено' },
  today: { pill: 'amber', label: 'сдать сегодня' },
  due: { pill: 'violet', label: 'задано' },
  open: { pill: 'violet', label: 'задано' },
}
