// Дорожная карта: открытая карта, варианты для прикрепления (репетитор), репетиторы ученика.
import { defineStore } from 'pinia'

export const useRoadmapStore = defineStore('roadmap', {
  state: () => ({
    key: '', // 'tutor:<studentUserId>' | 'student:<tutorUserId>'
    map: null, // { tutor, student, can_edit, cards }
    options: null, // { lessons, quizzes }
    partners: [],
  }),
  actions: {
    setMap(key, map) {
      this.key = key
      this.map = map
    },
    putCard(card) {
      if (!this.map) return
      const i = this.map.cards.findIndex((c) => c.id === card.id)
      if (i >= 0) this.map.cards.splice(i, 1, card)
      else this.map.cards.push(card)
    },
    dropCard(cardId) {
      if (this.map) this.map.cards = this.map.cards.filter((c) => c.id !== cardId)
    },
    setOrder(ids) {
      if (!this.map) return
      const byId = new Map(this.map.cards.map((c) => [c.id, c]))
      this.map.cards = ids.map((id, i) => ({ ...byId.get(id), position: i + 1 })).filter((c) => c.id)
    },
  },
})
