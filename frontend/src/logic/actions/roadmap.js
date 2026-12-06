// Дорожная карта ученика: просмотр, карточки, перенос по дорожкам и цепочке, домашние задания, итог урока.
import {
  deleteHomeworkDone, deleteRoadmapCard, fetchRoadmapOptions, fetchRoadmapPartners, fetchStudentHomework,
  fetchStudentRoadmap, fetchTutorRoadmap, patchRoadmapCard, postRoadmapCard, putHomeworkDone, putLessonSummary,
  putRoadmapOrder,
} from '../api/index.js'
import { useRoadmapStore } from '../store/index.js'
import { planMove } from '../utils/roadmap.js'
import { explainValidation } from './modules.js'

const explained = (fn) => async (...args) => {
  try {
    return await fn(...args)
  } catch (error) {
    throw explainValidation(error)
  }
}

export async function loadTutorRoadmap(studentUserId) {
  const store = useRoadmapStore()
  const key = `tutor:${studentUserId}`
  if (store.key !== key) store.setMap(key, null)
  const map = await fetchTutorRoadmap(studentUserId)
  store.setMap(key, map)
  return map
}

export async function loadStudentRoadmap(tutorUserId) {
  const store = useRoadmapStore()
  const key = `student:${tutorUserId}`
  if (store.key !== key) store.setMap(key, null)
  const map = await fetchStudentRoadmap(tutorUserId)
  store.setMap(key, map)
  return map
}

export async function loadRoadmapPartners() {
  const data = await fetchRoadmapPartners()
  useRoadmapStore().partners = data.items || []
  return useRoadmapStore().partners
}

export async function loadRoadmapOptions(studentUserId) {
  const options = await fetchRoadmapOptions(studentUserId)
  useRoadmapStore().options = options
  return options
}

export const addRoadmapCard = explained(async (studentUserId, data) => {
  const card = await postRoadmapCard(studentUserId, data)
  useRoadmapStore().putCard(card)
  return card
})

export const saveRoadmapCard = explained(async (cardId, changes) => {
  const card = await patchRoadmapCard(cardId, changes)
  useRoadmapStore().putCard(card)
  return card
})

export async function removeRoadmapCard(cardId) {
  await deleteRoadmapCard(cardId)
  useRoadmapStore().dropCard(cardId)
}

// Перенос карточки на дорожку lane и/или на место index в цепочке.
// Карта меняется сразу; при ошибке сервера — перечитывается, ошибка возвращается вызывающему.
export async function moveRoadmapCard(studentUserId, cardId, target) {
  const store = useRoadmapStore()
  const plan = planMove(store.map?.cards || [], cardId, target)
  if (!plan || (!plan.laneChanged && !plan.orderChanged)) return
  const card = store.map.cards.find((c) => c.id === cardId)
  if (plan.laneChanged) store.putCard({ ...card, lane: plan.lane })
  if (plan.orderChanged) store.setOrder(plan.ids)
  try {
    if (plan.laneChanged) store.putCard(await patchRoadmapCard(cardId, { lane: plan.lane }))
    if (plan.orderChanged) await putRoadmapOrder(studentUserId, plan.ids)
  } catch (error) {
    await loadTutorRoadmap(studentUserId).catch(() => {})
    throw error
  }
}

// ---------- домашние задания ученика ----------

export async function loadStudentHomework() {
  const items = await fetchStudentHomework()
  useRoadmapStore().homework = items
  return items
}

export const markHomeworkDone = explained(async (cardId, note) => {
  const card = await putHomeworkDone(cardId, note)
  useRoadmapStore().putCard(card)
  return card
})

export async function unmarkHomeworkDone(cardId) {
  const card = await deleteHomeworkDone(cardId)
  useRoadmapStore().putCard(card)
  return card
}

// ---------- итог урока ----------

export const saveLessonSummary = explained((lessonId, text) => putLessonSummary(lessonId, text))
