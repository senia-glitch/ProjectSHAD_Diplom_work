// Дорожная карта: расчёты без UI (порядок цепочки, перенос карточки).
import { ROADMAP_LANES } from '../constants/roadmapLanes.js'

const LANE_ORDER = ROADMAP_LANES.map((l) => l.value)

// Номер колонки дорожки (0..3); неизвестная дорожка — «Входящие».
export function laneIndex(lane) {
  const i = LANE_ORDER.indexOf(lane)
  return i < 0 ? 0 : i
}

// Соседняя дорожка слева (-1) или справа (+1); на краю — null.
export function neighbourLane(lane, step) {
  const i = laneIndex(lane) + step
  return i >= 0 && i < LANE_ORDER.length ? LANE_ORDER[i] : null
}

// Порядок id после переноса карточки cardId на место toIndex (индекс в итоговой цепочке).
export function reorderIds(ids, cardId, toIndex) {
  const rest = ids.filter((id) => id !== cardId)
  if (rest.length === ids.length) return [...ids]
  const at = Math.max(0, Math.min(rest.length, toIndex))
  return [...rest.slice(0, at), cardId, ...rest.slice(at)]
}

// Перенос карточки: новая дорожка и место в цепочке → { lane, ids, laneChanged, orderChanged }.
export function planMove(cards, cardId, { lane, index }) {
  const card = cards.find((c) => c.id === cardId)
  if (!card) return null
  const ids = cards.map((c) => c.id)
  const nextIds = index === undefined || index === null ? ids : reorderIds(ids, cardId, index)
  const nextLane = lane || card.lane
  return {
    lane: nextLane,
    ids: nextIds,
    laneChanged: nextLane !== card.lane,
    orderChanged: nextIds.some((id, i) => id !== ids[i]),
  }
}

// Результат теста на карточке: «8 из 10 (80%)».
export function quizScoreText(result) {
  if (!result) return ''
  const max = Number(result.max_score) || 0
  const score = Number(result.score) || 0
  const pct = max ? Math.round((score / max) * 100) : 0
  const num = (n) => (Number.isInteger(n) ? String(n) : n.toFixed(1))
  return `${num(score)} из ${num(max)} (${pct}%)`
}

const MONTHS = ['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек']
const PARTS = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/

// «9 дек 2026» — дата создания карточки (время уже в поясе пользователя).
export function roadmapDate(iso) {
  const m = PARTS.exec(String(iso || ''))
  return m ? `${Number(m[3])} ${MONTHS[Number(m[2]) - 1]} ${m[1]}` : ''
}

// «9 дек, 06:00» — время урока на карточке.
export function roadmapLessonTime(iso) {
  const m = PARTS.exec(String(iso || ''))
  if (!m) return ''
  return `${Number(m[3])} ${MONTHS[Number(m[2]) - 1]}${m[4] ? `, ${m[4]}:${m[5]}` : ''}`
}

// Ключ плашки статуса урока для ученика: отменённая запись важнее статуса урока.
export function roadmapLessonState(lesson) {
  if (!lesson) return ''
  return lesson.cancelled_for_student ? 'STUDENT_CANCELLED' : (lesson.status || 'SCHEDULED')
}

// Соединительная линия цепочки: вниз → по горизонтали в промежутке между строками → вниз,
// углы скруглены. a, b — точки выхода и входа { x, y }; midY — уровень горизонтального участка.
export function connectorPath(a, b, midY = (a.y + b.y) / 2, radius = 10) {
  const dx = b.x - a.x
  if (Math.abs(dx) < 1) return `M${a.x} ${a.y}V${b.y}`
  const dir = dx > 0 ? 1 : -1
  const r = Math.max(0, Math.min(radius, Math.abs(dx) / 2, midY - a.y, b.y - midY))
  return [
    `M${a.x} ${a.y}`,
    `V${midY - r}`,
    `Q${a.x} ${midY} ${a.x + dir * r} ${midY}`,
    `H${b.x - dir * r}`,
    `Q${b.x} ${midY} ${b.x} ${midY + r}`,
    `V${b.y}`,
  ].join('')
}

// Состояние домашнего задания на дату todayIso (YYYY-MM-DD, пояс пользователя):
// done — ученик отметил; overdue — срок прошёл; today — срок сегодня; due — срок впереди; open — без срока.
export function homeworkState(homework, todayIso) {
  if (!homework) return ''
  if (homework.done_at) return 'done'
  const due = homework.due_date
  if (!due) return 'open'
  const today = String(todayIso || '').slice(0, 10)
  if (due < today) return 'overdue'
  return due === today ? 'today' : 'due'
}

// «до 15 янв» — срок задания (дата без времени).
export function homeworkDueText(dueIso) {
  const m = PARTS.exec(String(dueIso || ''))
  return m ? `до ${Number(m[3])} ${MONTHS[Number(m[2]) - 1]}` : ''
}

// Заголовок задания в списке: первая содержательная строка текста, иначе тест или урок.
export function homeworkTitle(card) {
  const line = String(card?.text || '').split('\n')
    .map((s) => s.replace(/^[#>*\-\s\d.]+/, '').replace(/[*_`]/g, '').trim())
    .find(Boolean)
  if (line) return line.length > 90 ? `${line.slice(0, 89)}…` : line
  if (card?.quiz) return `Тест «${card.quiz.title}»`
  if (card?.lesson) return `Задание к уроку ${roadmapLessonTime(card.lesson.start_time)}`
  return 'Домашнее задание'
}
