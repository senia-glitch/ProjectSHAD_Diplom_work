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
