import { describe, expect, it } from 'vitest'
import {
  homeworkDueText, homeworkState, homeworkTitle, laneIndex, neighbourLane, planMove, quizScoreText, reorderIds,
} from './roadmap.js'

describe('roadmap utils', () => {
  it('maps lanes to columns', () => {
    expect(laneIndex('inbox')).toBe(0)
    expect(laneIndex('done')).toBe(3)
    expect(laneIndex('???')).toBe(0)
    expect(neighbourLane('inbox', -1)).toBeNull()
    expect(neighbourLane('planned', 1)).toBe('progress')
    expect(neighbourLane('done', 1)).toBeNull()
  })

  it('reorders the chain', () => {
    expect(reorderIds([1, 2, 3, 4], 4, 0)).toEqual([4, 1, 2, 3])
    expect(reorderIds([1, 2, 3, 4], 1, 3)).toEqual([2, 3, 4, 1])
    expect(reorderIds([1, 2, 3], 2, 99)).toEqual([1, 3, 2])
    expect(reorderIds([1, 2, 3], 9, 0)).toEqual([1, 2, 3])
  })

  it('plans a move between lanes and places', () => {
    const cards = [{ id: 1, lane: 'inbox' }, { id: 2, lane: 'planned' }, { id: 3, lane: 'done' }]
    expect(planMove(cards, 2, { lane: 'done' })).toEqual({ lane: 'done', ids: [1, 2, 3], laneChanged: true, orderChanged: false })
    expect(planMove(cards, 3, { index: 0 })).toEqual({ lane: 'done', ids: [3, 1, 2], laneChanged: false, orderChanged: true })
    expect(planMove(cards, 7, { lane: 'done' })).toBeNull()
  })

  it('formats quiz score', () => {
    expect(quizScoreText({ score: 8, max_score: 10 })).toBe('8 из 10 (80%)')
    expect(quizScoreText({ score: 1.5, max_score: 2 })).toBe('1.5 из 2 (75%)')
    expect(quizScoreText(null)).toBe('')
  })
})

describe('roadmap formatting and connectors', async () => {
  const { roadmapDate, roadmapLessonTime, roadmapLessonState, connectorPath } = await import('./roadmap.js')

  it('formats dates in Russian', () => {
    expect(roadmapDate('2026-12-06T05:30:00')).toBe('6 дек 2026')
    expect(roadmapLessonTime('2026-05-09T06:00:00')).toBe('9 мая, 06:00')
    expect(roadmapDate('')).toBe('')
  })

  it('prefers cancelled participation over lesson status', () => {
    expect(roadmapLessonState({ status: 'FINISHED', cancelled_for_student: true })).toBe('STUDENT_CANCELLED')
    expect(roadmapLessonState({ status: 'NO_SHOW' })).toBe('NO_SHOW')
    expect(roadmapLessonState(null)).toBe('')
  })

  it('draws straight and rounded orthogonal links', () => {
    expect(connectorPath({ x: 10, y: 0 }, { x: 10, y: 40 })).toBe('M10 0V40')
    expect(connectorPath({ x: 0, y: 0 }, { x: 100, y: 40 }, 20, 10)).toBe('M0 0V10Q0 20 10 20H90Q100 20 100 30V40')
    expect(connectorPath({ x: 100, y: 0 }, { x: 0, y: 40 }, 20, 10)).toBe('M100 0V10Q100 20 90 20H10Q0 20 0 30V40')
    // Узкий зазор: радиус не больше половины расстояния.
    expect(connectorPath({ x: 0, y: 0 }, { x: 6, y: 40 }, 20, 10)).toBe('M0 0V17Q0 20 3 20H3Q6 20 6 23V40')
  })
})

describe('homework', () => {
  it('derives the state from the due date and the student mark', () => {
    expect(homeworkState(null, '2026-12-06')).toBe('')
    expect(homeworkState({ due_date: null, done_at: null }, '2026-12-06')).toBe('open')
    expect(homeworkState({ due_date: '2026-12-05', done_at: null }, '2026-12-06T10:00:00')).toBe('overdue')
    expect(homeworkState({ due_date: '2026-12-06', done_at: null }, '2026-12-06')).toBe('today')
    expect(homeworkState({ due_date: '2026-12-09', done_at: null }, '2026-12-06')).toBe('due')
    expect(homeworkState({ due_date: '2026-12-01', done_at: '2026-12-02T10:00:00' }, '2026-12-06')).toBe('done')
  })

  it('formats the due date and the title', () => {
    expect(homeworkDueText('2027-01-15')).toBe('до 15 янв')
    expect(homeworkDueText('')).toBe('')
    expect(homeworkTitle({ text: '## Дроби: **сложение**\n- 5 задач' })).toBe('Дроби: сложение')
    expect(homeworkTitle({ text: '', quiz: { title: 'Проценты' } })).toBe('Тест «Проценты»')
    expect(homeworkTitle({ text: ' ', lesson: { start_time: '2026-12-09T06:00:00' } })).toBe('Задание к уроку 9 дек, 06:00')
    expect(homeworkTitle({})).toBe('Домашнее задание')
  })
})
