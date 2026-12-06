<template>
  <article
    class="rm-card"
    :class="{ 'rm-card--drag': dragging, 'rm-card--grab': draggableCard }"
    :style="{ '--lane': laneColor }"
    :draggable="draggableCard"
    @dragstart="onDragStart"
    @dragend="$emit('dragend')"
  >
    <header class="rm-card-head">
      <button type="button" class="rm-card-open" :aria-label="`Открыть карточку от ${createdText}`" @click="$emit('open')">
        <span class="rm-date">{{ createdText }}</span>
      </button>
      <div v-if="editable" class="rm-tools">
        <button type="button" class="ibtn" :disabled="!canLeft" data-tip="Левее" aria-label="Перенести на дорожку левее" @click="$emit('lane', -1)"><UiIcon name="arrowLeft" /></button>
        <button type="button" class="ibtn" :disabled="!canRight" data-tip="Правее" aria-label="Перенести на дорожку правее" @click="$emit('lane', 1)"><UiIcon name="arrowRight" /></button>
        <button type="button" class="ibtn" :disabled="first" data-tip="Выше" aria-label="Поднять в цепочке" @click="$emit('step', -1)"><UiIcon name="arrowUp" /></button>
        <button type="button" class="ibtn" :disabled="last" data-tip="Ниже" aria-label="Опустить в цепочке" @click="$emit('step', 1)"><UiIcon name="arrowDown" /></button>
      </div>
    </header>

    <ul v-if="card.lesson || card.quiz || card.homework" class="rm-facts">
      <li v-if="card.homework" class="rm-fact-hw">
        <UiIcon name="pin" />
        <span class="rm-fact-text">{{ dueText ? `Задание ${dueText}` : 'Домашнее задание' }}</span>
        <span class="pill" :class="`pill-${hwPill.pill}`">{{ hwPill.label }}</span>
      </li>
      <li v-if="card.lesson">
        <UiIcon name="calendar" />
        <span class="rm-fact-text">Урок {{ lessonTime }}<span v-if="card.lesson.summary" class="rm-has-summary" title="Есть итог урока"> · итог</span></span>
        <span class="pill" :class="`pill-${lessonPill.pill}`">{{ lessonPill.label }}</span>
      </li>
      <li v-if="card.quiz">
        <UiIcon name="tests" />
        <span class="rm-fact-text" :title="card.quiz.title">{{ card.quiz.title }}</span>
        <span v-if="card.quiz.last_result" class="pill pill-green">{{ scoreText }}</span>
        <span v-else class="pill pill-gray">не пройден</span>
      </li>
    </ul>

    <div v-if="card.text" class="rm-text"><MarkdownView :source="card.text" clamp /></div>
    <p v-else-if="!card.lesson && !card.quiz && !card.homework" class="rm-empty">Пустая карточка — нажмите, чтобы заполнить</p>
  </article>
</template>

<script setup>
// Узел дорожной карты: дата создания, урок и тест плашками, начало Markdown-текста.
// Вся карточка открывается кликом (кнопка-дата растянута на карточку); перенос — значками и перетаскиванием.
import { computed } from 'vue'
import { UiIcon } from '../../components/index.js'
import MarkdownView from '../../components/MarkdownView.vue'
import { HOMEWORK_PILLS, ROADMAP_LANES, ROADMAP_LESSON_PILLS } from '../../../logic/constants/index.js'
import {
  homeworkDueText, homeworkState, neighbourLane, quizScoreText, roadmapDate, roadmapLessonState, roadmapLessonTime, userNowIso,
} from '../../../logic/utils/index.js'

const props = defineProps({
  card: { type: Object, required: true },
  editable: { type: Boolean, default: false },
  draggableCard: { type: Boolean, default: false },
  first: { type: Boolean, default: false },
  last: { type: Boolean, default: false },
  dragging: { type: Boolean, default: false },
})
const emit = defineEmits(['open', 'lane', 'step', 'dragstart', 'dragend'])

const createdText = computed(() => roadmapDate(props.card.created_at))
const laneColor = computed(() => (ROADMAP_LANES.find((l) => l.value === props.card.lane) || ROADMAP_LANES[0]).color)
const canLeft = computed(() => !!neighbourLane(props.card.lane, -1))
const canRight = computed(() => !!neighbourLane(props.card.lane, 1))
const lessonTime = computed(() => roadmapLessonTime(props.card.lesson?.start_time))
const lessonPill = computed(() => ROADMAP_LESSON_PILLS[roadmapLessonState(props.card.lesson)] || { pill: 'gray', label: props.card.lesson?.status || '' })
const hwPill = computed(() => HOMEWORK_PILLS[homeworkState(props.card.homework, userNowIso())] || HOMEWORK_PILLS.open)
const dueText = computed(() => homeworkDueText(props.card.homework?.due_date))
const scoreText = computed(() => quizScoreText(props.card.quiz?.last_result))

function onDragStart(event) {
  if (!props.draggableCard) return
  event.dataTransfer.effectAllowed = 'move'
  event.dataTransfer.setData('text/plain', String(props.card.id))
  emit('dragstart')
}
</script>

<style scoped>
.rm-card {
  position: relative; z-index: 2; display: grid; gap: 8px; min-width: 0; padding: 12px 12px 12px 16px;
  border: 1px solid var(--line); border-radius: var(--r-lg); background: var(--surface);
  transition: border-color var(--t) var(--ease), opacity var(--t) var(--ease);
}
.rm-card::before { content: ''; position: absolute; left: 0; top: 12px; bottom: 12px; width: 3px; border-radius: 0 3px 3px 0; background: var(--lane); }
.rm-card:hover, .rm-card:focus-within { border-color: var(--accent); }
.rm-card--grab { cursor: grab; }
.rm-card--drag { opacity: .4; }

.rm-card-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; min-height: 20px; }
/* Кнопка-дата растянута на всю карточку: кликабельна вся карточка, значки — поверх. */
.rm-card-open { all: unset; cursor: pointer; }
.rm-card-open::after { content: ''; position: absolute; inset: 0; border-radius: inherit; }
.rm-card-open:focus-visible::after { outline: 2px solid var(--accent); outline-offset: 2px; }
.rm-date { font-size: 12.5px; color: var(--muted); font-variant-numeric: tabular-nums; white-space: nowrap; }

/* Значки переноса — панелью поверх правого верхнего угла, при наведении или фокусе.
   На сенсорных экранах — отдельной строкой внизу карточки, всегда видны. */
.rm-tools {
  position: absolute; z-index: 1; top: 6px; right: 6px; display: flex; padding: 2px; border: 1px solid var(--line);
  border-radius: 10px; background: var(--surface); box-shadow: var(--shadow-sm);
  opacity: 0; visibility: hidden; transition: opacity var(--t) var(--ease), visibility var(--t) var(--ease);
}
.rm-card:hover .rm-tools, .rm-card:focus-within .rm-tools { opacity: 1; visibility: visible; }
@media (hover: none) {
  .rm-card-head { flex-wrap: wrap; row-gap: 4px; }
  .rm-tools { position: relative; margin: -4px -4px -4px auto; padding: 0; border: 0; background: none; box-shadow: none; opacity: 1; visibility: visible; }
}
.rm-tools .ibtn { width: 28px; height: 28px; }
.rm-tools .ibtn :deep(.ui-icon) { width: 15px; height: 15px; }
.rm-tools .ibtn:disabled { opacity: .3; cursor: default; background: transparent; color: var(--muted); }
.rm-tools [data-tip]::after { top: auto; bottom: calc(100% + 6px); transform: translate(-50%, 3px); }
.rm-tools [data-tip]:hover::after, .rm-tools [data-tip]:focus-visible::after { transform: translate(-50%, 0); }

.rm-facts { display: grid; gap: 6px; margin: 0; padding: 0; list-style: none; }
.rm-facts li { display: grid; grid-template-columns: 15px minmax(0, 1fr); align-items: center; gap: 4px 8px; font-size: 13px; color: var(--text); }
.rm-facts :deep(.ui-icon) { width: 15px; height: 15px; color: var(--muted); }
.rm-fact-text { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rm-facts .pill { grid-column: 2; justify-self: start; }
.rm-fact-hw :deep(.ui-icon) { color: var(--accent); }
.rm-has-summary { color: var(--muted); }

.rm-text { min-width: 0; }
.rm-text :deep(.prose) { font-size: 13px; line-height: 1.5; max-width: none; color: var(--text); }
.rm-text :deep(.prose.clamp) { max-height: 4.5em; overflow: hidden; }
.rm-text :deep(.prose.clamp.is-cut) { -webkit-mask-image: linear-gradient(#000 50%, transparent); mask-image: linear-gradient(#000 50%, transparent); }
.rm-text :deep(.prose > *) { margin: 0 0 .2em; }
.rm-text :deep(.prose :is(h1, h2, h3, h4)) { font-size: 13.5px; margin: 0 0 .2em; }
.rm-text :deep(.prose :is(ul, ol)) { margin: 0; padding-left: 1.2em; }
.rm-text :deep(.prose li) { margin: 0; }
.rm-empty { margin: 0; font-size: 12.5px; color: var(--muted); }
</style>
