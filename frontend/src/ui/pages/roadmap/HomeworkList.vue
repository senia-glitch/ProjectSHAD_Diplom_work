<template>
  <section v-if="items.length" class="hw" data-onb="homework-list" aria-labelledby="hw-title">
    <header class="hw-head">
      <h2 id="hw-title">Задания <small>{{ active.length }}</small></h2>
      <button v-if="done.length" type="button" class="btn ghost small" :aria-expanded="showDone" @click="showDone = !showDone">
        {{ showDone ? 'Скрыть выполненные' : `Выполненные · ${done.length}` }}
      </button>
    </header>
    <p v-if="!active.length" class="muted hw-none">Все задания выполнены.</p>
    <ul class="hw-list">
      <li v-for="item in visible" :key="item.card.id">
        <router-link :to="`/roadmap/${item.tutor.user_id}?card=${item.card.id}`" class="hw-item" :class="`hw-item--${item.state}`">
          <span class="hw-mark" aria-hidden="true"><UiIcon :name="item.state === 'done' ? 'check' : 'pin'" /></span>
          <span class="hw-main">
            <span class="hw-title">{{ item.title }}</span>
            <span class="hw-meta">{{ item.tutor.name }}<template v-if="item.due"> · {{ item.due }}</template></span>
          </span>
          <span class="pill" :class="`pill-${item.pill.pill}`">{{ item.pill.label }}</span>
        </router-link>
      </li>
    </ul>
  </section>
  <p v-else-if="error" class="error-text" role="alert">{{ error }}</p>
</template>

<script setup>
// Задания ученика у всех репетиторов: невыполненные по сроку, выполненные — по кнопке.
// Пункт ведёт на карту репетитора и открывает карточку задания.
import { computed, onMounted, ref } from 'vue'
import { UiIcon } from '../../components/index.js'
import { HOMEWORK_PILLS } from '../../../logic/constants/index.js'
import { loadStudentHomework } from '../../../logic/actions/index.js'
import { useRoadmapStore } from '../../../logic/store/index.js'
import { homeworkDueText, homeworkState, homeworkTitle, userNowIso } from '../../../logic/utils/index.js'

const store = useRoadmapStore()
const error = ref('')
const showDone = ref(false)

const items = computed(() => {
  const today = userNowIso()
  return (store.homework || []).map((i) => {
    const state = homeworkState(i.card.homework, today)
    return { ...i, state, pill: HOMEWORK_PILLS[state], title: homeworkTitle(i.card), due: homeworkDueText(i.card.homework.due_date) }
  })
})
const active = computed(() => items.value.filter((i) => i.state !== 'done'))
const done = computed(() => items.value.filter((i) => i.state === 'done'))
const visible = computed(() => (showDone.value ? [...active.value, ...done.value] : active.value))

onMounted(async () => {
  try {
    await loadStudentHomework()
  } catch (e) {
    error.value = e.message || 'Не удалось загрузить задания'
  }
})
</script>

<style scoped>
.hw { display: grid; gap: 12px; margin-bottom: 24px; padding: 16px; border: 1px solid var(--line); border-radius: var(--r-lg); background: var(--surface); }
.hw-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.hw-head h2 { margin: 0; font-size: 16px; }
.hw-head small { margin-left: 4px; color: var(--muted); font-weight: 500; font-variant-numeric: tabular-nums; }
.hw-none { margin: 0; font-size: 13.5px; }
.hw-list { display: grid; gap: 4px; margin: 0; padding: 0; list-style: none; }
.hw-item {
  display: flex; align-items: center; gap: 12px; min-width: 0; padding: 8px 10px; border-radius: var(--r);
  color: var(--text); transition: background-color var(--t) var(--ease);
}
.hw-item:hover { background: var(--surface-2); text-decoration: none; }
.hw-item:focus-visible { outline: 2px solid var(--accent); outline-offset: 0; }
.hw-mark { display: grid; place-items: center; flex: none; width: 30px; height: 30px; border-radius: 9px; background: var(--accent-soft); color: var(--accent); }
.hw-mark :deep(.ui-icon) { width: 16px; height: 16px; }
.hw-item--overdue .hw-mark { background: rgba(255, 143, 134, .14); color: var(--danger); }
.hw-item--done .hw-mark { background: color-mix(in srgb, var(--ok) 16%, transparent); color: var(--ok); }
.hw-item--done .hw-title { color: var(--muted); }
.hw-main { display: grid; gap: 2px; min-width: 0; flex: 1; }
.hw-title { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 14px; font-weight: 500; }
.hw-meta { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 12.5px; color: var(--muted); }
.hw-item .pill { flex: none; }
</style>
