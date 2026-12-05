// Дорожки дорожной карты ученика: порядок колонок, подписи и цвет индикатора.
export const ROADMAP_LANES = [
  { value: 'inbox', label: 'Входящие', hint: 'Не распределено', color: 'var(--muted)' },
  { value: 'planned', label: 'В планах', hint: 'Запланировано', color: 'var(--accent)' },
  { value: 'progress', label: 'В работе', hint: 'В процессе', color: 'var(--amber)' },
  { value: 'done', label: 'Пройдено', hint: 'Выполнено', color: 'var(--ok)' },
]

export const ROADMAP_TEXT_MAX = 20000
