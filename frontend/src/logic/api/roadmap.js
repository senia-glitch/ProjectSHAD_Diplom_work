// Дорожная карта ученика: карта пары «репетитор — ученик», карточки и порядок цепочки.
import { apiFetch } from './client.js'
import { toUserTime } from '../utils/tz.js'

const V1 = '/api/v1/roadmap'

// Время с сервера (UTC) — в поясе пользователя, как во всём приложении.
const lessonToUser = (l) => (l ? { ...l, start_time: toUserTime(l.start_time), end_time: toUserTime(l.end_time) } : null)
export function roadmapCardToUser(c) {
  const quiz = c.quiz && c.quiz.last_result
    ? { ...c.quiz, last_result: { ...c.quiz.last_result, submitted_at: toUserTime(c.quiz.last_result.submitted_at) } }
    : c.quiz
  const homework = c.homework ? { ...c.homework, done_at: c.homework.done_at ? toUserTime(c.homework.done_at) : null } : null
  return {
    ...c, created_at: toUserTime(c.created_at), updated_at: toUserTime(c.updated_at), lesson: lessonToUser(c.lesson), quiz, homework,
  }
}
const mapToUser = (m) => ({ ...m, cards: (m.cards || []).map(roadmapCardToUser) })

export const fetchTutorRoadmap = async (studentUserId) => mapToUser(await apiFetch(`${V1}/students/${studentUserId}`))
export const fetchStudentRoadmap = async (tutorUserId) => mapToUser(await apiFetch(`${V1}/tutors/${tutorUserId}`))
export const fetchRoadmapPartners = () => apiFetch(`${V1}/tutors`)
export async function fetchRoadmapOptions(studentUserId) {
  const data = await apiFetch(`${V1}/students/${studentUserId}/options`)
  return { ...data, lessons: (data.lessons || []).map(lessonToUser) }
}
export const postRoadmapCard = async (studentUserId, body) =>
  roadmapCardToUser(await apiFetch(`${V1}/students/${studentUserId}/cards`, { method: 'POST', body }))
export const patchRoadmapCard = async (cardId, body) =>
  roadmapCardToUser(await apiFetch(`${V1}/cards/${cardId}`, { method: 'PATCH', body }))
export const deleteRoadmapCard = (cardId) => apiFetch(`${V1}/cards/${cardId}`, { method: 'DELETE' })
export const putRoadmapOrder = (studentUserId, cardIds) =>
  apiFetch(`${V1}/students/${studentUserId}/order`, { method: 'PUT', body: { card_ids: cardIds } })

// Домашние задания ученика (все репетиторы) и его отметка «выполнил».
export async function fetchStudentHomework() {
  const data = await apiFetch(`${V1}/homework`)
  return (data.items || []).map((i) => ({ ...i, card: roadmapCardToUser(i.card) }))
}
export const putHomeworkDone = async (cardId, note) =>
  roadmapCardToUser(await apiFetch(`${V1}/cards/${cardId}/done`, { method: 'PUT', body: { note: note || '' } }))
export const deleteHomeworkDone = async (cardId) =>
  roadmapCardToUser(await apiFetch(`${V1}/cards/${cardId}/done`, { method: 'DELETE' }))

// Итог урока (пишет репетитор урока; пустой текст удаляет итог).
export async function putLessonSummary(lessonId, text) {
  const data = await apiFetch(`${V1}/lessons/${lessonId}/summary`, { method: 'PUT', body: { text: text || '' } })
  return { ...data, updated_at: data.updated_at ? toUserTime(data.updated_at) : null }
}
