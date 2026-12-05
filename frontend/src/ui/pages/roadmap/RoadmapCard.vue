<template>
  <article
    class="rm-card"
    :class="{ 'rm-card--drag': dragging }"
    :style="{ '--lane': laneColor }"
    :draggable="editable"
    tabindex="0"
    :aria-label="`Карточка от ${createdText}`"
    @dragstart="onDragStart"
    @dragend="$emit('dragend')"
    @keydown.enter.self.prevent="$emit('open')"
    @click="$emit('open')"
  >
    <header class="rm-card-head">
      <span class="rm-date" title="Дата создания">{{ createdText }}</span>
      <div v-if="editable" class="rm-tools" @click.stop>
        <button type="button" class="rm-tool" :disabled="!canLeft" aria-label="На дорожку левее" title="Левее" @click="$emit('lane', -1)">←</button>
        <button type="button" class="rm-tool" :disabled="!canRight" aria-label="На дорожку правее" title="Правее" @click="$emit('lane', 1)">→</button>
        <button type="button" class="rm-tool" :disabled="first" aria-label="Выше в цепочке" title="Выше" @click="$emit('step', -1)">↑</button>
        <button type="button" class="rm-tool" :disabled="last" aria-label="Ниже в цепочке" title="Ниже" @click="$emit('step', 1)">↓</button>
      </div>
    </header>

    <div v-if="card.lesson || card.quiz" class="rm-links">
      <span v-if="card.lesson" class="rm-chip" :title="lessonTitle">
        <UiIcon name="calendar" />
        <span class="rm-nowrap">{{ lessonText }}</span>
        <em :style="{ color: lessonStatusColor }">{{ lessonStatusText }}</em>
      </span>
      <span v-if="card.quiz" class="rm-chip" :title="card.quiz.title">
        <UiIcon name="tests" />
        <span class="rm-chip-text">{{ card.quiz.title }}</span>
        <em v-if="card.quiz.last_result" class="rm-ok">{{ scoreText }}</em>
        <em v-else class="rm-muted">не пройден</em>
      </span>
    </div>

    <div v-if="card.text" class="pp rm-text"><MarkdownView :source="card.text" clamp /></div>
    <p v-else-if="!card.lesson && !card.quiz" class="rm-empty">Пустая карточка</p>
  </article>
</template>

<script setup>
// Узел дорожной карты: дата создания, урок и тест, начало Markdown-текста.
// Репетитору — перенос кнопками (дорожка, место в цепочке) и перетаскиванием.
import { computed } from 'vue'
import { UiIcon } from '../../components/index.js'
import MarkdownView from '../../components/MarkdownView.vue'
import { LESSON_STATUSES, ROADMAP_LANES } from '../../../logic/constants/index.js'
import { fmtDateTime, neighbourLane, quizScoreText, toDateStr } from '../../../logic/utils/index.js'

const props = defineProps({
  card: { type: Object, required: true },
  editable: { type: Boolean, default: false },
  first: { type: Boolean, default: false },
  last: { type: Boolean, default: false },
  dragging: { type: Boolean, default: false },
})
const emit = defineEmits(['open', 'lane', 'step', 'dragstart', 'dragend'])

const ruDate = (iso) => {
  const d = toDateStr(iso)
  return d ? d.split('-').reverse().join('.') : ''
}
const createdText = computed(() => ruDate(props.card.created_at))
const laneColor = computed(() => (ROADMAP_LANES.find((l) => l.value === props.card.lane) || ROADMAP_LANES[0]).color)
const canLeft = computed(() => !!neighbourLane(props.card.lane, -1))
const canRight = computed(() => !!neighbourLane(props.card.lane, 1))

const lessonText = computed(() => {
  const l = props.card.lesson
  return l ? `Урок ${fmtDateTime(l.start_time).slice(8, 10)}.${fmtDateTime(l.start_time).slice(5, 7)} ${fmtDateTime(l.start_time).slice(11)}` : ''
})
const lessonTitle = computed(() => (props.card.lesson ? `Урок ${fmtDateTime(props.card.lesson.start_time)}` : ''))
const lessonStatus = computed(() => LESSON_STATUSES.find((s) => s.value === props.card.lesson?.status))
const lessonStatusText = computed(() => {
  if (props.card.lesson?.cancelled_for_student) return 'запись отменена'
  return (lessonStatus.value?.label || props.card.lesson?.status || '').toLowerCase()
})
const lessonStatusColor = computed(() => (props.card.lesson?.cancelled_for_student ? 'var(--danger)' : 'var(--muted)'))
const scoreText = computed(() => quizScoreText(props.card.quiz?.last_result))

function onDragStart(event) {
  if (!props.editable) return
  event.dataTransfer.effectAllowed = 'move'
  event.dataTransfer.setData('text/plain', String(props.card.id))
  emit('dragstart')
}
</script>

<style scoped>
.rm-card {
  position: relative; z-index: 1; display: grid; gap: 8px; min-width: 0;
  padding: 10px 12px 10px 14px; border: 1px solid var(--line); border-radius: var(--r);
  background: var(--surface); box-shadow: var(--shadow-sm); cursor: pointer;
  transition: border-color var(--t) var(--ease), transform var(--t) var(--ease), opacity var(--t) var(--ease);
}
.rm-card::before {
  content: ''; position: absolute; left: -1px; top: 8px; bottom: 8px; width: 3px; border-radius: 3px; background: var(--lane);
}
.rm-card:hover, .rm-card:focus-visible { border-color: var(--lane); outline: none; }
.rm-card[draggable='true'] { cursor: grab; }
.rm-card--drag { opacity: .45; }
.rm-card-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; min-height: 22px; }
.rm-date { font-size: 12px; color: var(--muted); font-variant-numeric: tabular-nums; }
.rm-tools { display: flex; gap: 2px; opacity: 0; transition: opacity var(--t) var(--ease); }
.rm-card:hover .rm-tools, .rm-card:focus-within .rm-tools { opacity: 1; }
@media (hover: none) { .rm-tools { opacity: 1; } }
.rm-tool {
  width: 24px; height: 22px; padding: 0; border: 1px solid var(--line); border-radius: 6px;
  background: transparent; color: var(--muted); font-size: 12px; line-height: 1; cursor: pointer;
}
.rm-tool:hover:not(:disabled) { color: var(--text); border-color: var(--line-strong); }
.rm-tool:disabled { opacity: .35; cursor: default; }
.rm-links { display: flex; flex-wrap: wrap; gap: 6px; }
.rm-chip {
  display: inline-flex; flex-wrap: wrap; align-items: center; gap: 2px 6px; max-width: 100%; padding: 3px 8px;
  border: 1px solid var(--line); border-radius: 8px; font-size: 12px; line-height: 1.4; color: var(--text);
}
.rm-chip :deep(.ui-icon) { width: 13px; height: 13px; flex: none; color: var(--muted); }
.rm-chip em { font-style: normal; white-space: nowrap; }
.rm-nowrap { white-space: nowrap; }
.rm-chip-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.rm-ok { color: var(--ok); }
.rm-muted { color: var(--muted); }
.rm-text { font-size: 13px; min-width: 0; }
.rm-text :deep(.prose) { font-size: 13px; line-height: 1.5; }
.rm-text :deep(.prose p), .rm-text :deep(.prose ul), .rm-text :deep(.prose ol) { margin: .25em 0; }
.rm-text :deep(.prose h1), .rm-text :deep(.prose h2), .rm-text :deep(.prose h3) { font-size: 14px; margin: .2em 0; }
.rm-text :deep(.prose.clamp) { max-height: 4.8em; overflow: hidden; }
.rm-empty { margin: 0; font-size: 12px; color: var(--muted); font-style: italic; }
</style>
