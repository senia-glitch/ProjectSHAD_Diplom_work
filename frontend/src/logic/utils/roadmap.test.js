import { describe, expect, it } from 'vitest'
import { laneIndex, neighbourLane, planMove, quizScoreText, reorderIds } from './roadmap.js'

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
