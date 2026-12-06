<template>
  <dialog ref="dialogRef" class="dlg rm-dlg" :aria-labelledby="titleId" @close="$emit('closed')">
    <form method="dialog" class="rm-form" @submit.prevent="save">
      <header class="rm-dlg-head">
        <div class="rm-dlg-title">
          <h2 :id="titleId">{{ heading }}</h2>
          <span v-if="card" class="hint">создана {{ createdText }}</span>
        </div>
        <button type="button" class="ibtn" data-tip="Закрыть" aria-label="Закрыть" @click="close"><UiIcon name="close" /></button>
      </header>

      <template v-if="editable">
        <fieldset class="rm-lanes">
          <legend>Дорожка</legend>
          <label v-for="l in ROADMAP_LANES" :key="l.value" class="rm-lane-opt" :style="{ '--lane': l.color }">
            <input v-model="form.lane" type="radio" name="rm-lane" :value="l.value">
            <span class="rm-dot"></span>
            <span>{{ l.label }}</span>
          </label>
        </fieldset>

        <div class="rm-grid">
          <label>Урок
            <select v-model="form.lesson_id" :disabled="!options">
              <option :value="0">Без урока</option>
              <option v-for="l in lessonChoices" :key="l.id" :value="l.id">{{ lessonLabel(l) }}</option>
            </select>
          </label>
          <label>Тест
            <select v-model="form.quiz_id" :disabled="!options">
              <option :value="0">Без теста</option>
              <option v-for="q in quizChoices" :key="q.id" :value="q.id">{{ q.title }}</option>
            </select>
          </label>
        </div>
        <p v-if="optionsError" class="error-text">{{ optionsError }}</p>

        <div class="rm-text-field">
          <div class="rm-text-head">
            <span class="rm-label" :id="`${titleId}-text`">Текст</span>
            <div class="rm-seg" role="tablist" :aria-labelledby="`${titleId}-text`">
              <button type="button" role="tab" :aria-selected="!preview" :class="{ on: !preview }" @click="preview = false">Правка</button>
              <button type="button" role="tab" :aria-selected="preview" :class="{ on: preview }" @click="preview = true">Просмотр</button>
            </div>
          </div>
          <textarea
            v-if="!preview"
            v-model="form.text"
            rows="8"
            :maxlength="ROADMAP_TEXT_MAX"
            :aria-labelledby="`${titleId}-text`"
            placeholder="Что прошли, что задано, на что обратить внимание…"
          ></textarea>
          <div v-else class="rm-preview">
            <MarkdownView v-if="form.text.trim()" :source="form.text" />
            <p v-else class="muted">Текста пока нет</p>
          </div>
          <span class="hint">Markdown: **жирный**, # заголовок, - список, [ссылка](https://…)</span>
        </div>
      </template>

      <template v-else-if="card">
        <ul class="rm-read-facts">
          <li><span class="hint">Дорожка</span><span class="rm-read-lane" :style="{ '--lane': laneOf(card.lane).color }"><span class="rm-dot"></span>{{ laneOf(card.lane).label }}</span></li>
          <li v-if="card.lesson">
            <span class="hint">Урок</span>
            <span class="rm-read-value">
              <router-link :to="`/lessons/${card.lesson.id}`">{{ lessonLabel(card.lesson) }}</router-link>
              <span class="pill" :class="`pill-${lessonPill.pill}`">{{ lessonPill.label }}</span>
            </span>
          </li>
          <li v-if="card.quiz"><span class="hint">Тест</span><span class="rm-read-value">{{ card.quiz.title }}</span></li>
        </ul>
        <div class="rm-preview rm-preview--read">
          <MarkdownView v-if="card.text" :source="card.text" />
          <p v-else class="muted">Без описания</p>
        </div>
      </template>

      <div v-if="card?.quiz" class="rm-quiz">
        <UiIcon name="tests" />
        <span v-if="card.quiz.last_result" class="rm-quiz-text">
          Последний результат: <b>{{ quizScoreText(card.quiz.last_result) }}</b><template v-if="card.quiz.last_result.grade"> · {{ card.quiz.last_result.grade }}</template>
        </span>
        <span v-else class="rm-quiz-text">Тест ещё не пройден.</span>
        <span class="rm-quiz-links">
          <router-link v-if="card.quiz.last_result" :to="`/testing/results/${card.quiz.last_result.attempt_id}`">Результат</router-link>
          <router-link v-if="role === 'student' && card.quiz.available" :to="`/testing/take/${card.quiz.id}`">Пройти тест</router-link>
          <router-link v-else-if="role === 'tutor'" :to="`/testing/${card.quiz.id}`">Открыть тест</router-link>
        </span>
        <span v-if="role === 'tutor' && !card.quiz.available" class="hint rm-quiz-note">Ученику доступ к тесту не открыт — его выдают в разделе «Тесты».</span>
      </div>

      <p class="error-text" role="alert">{{ error }}</p>

      <footer class="rm-actions">
        <template v-if="confirmDelete">
          <span class="rm-confirm">Удалить карточку? Это нельзя отменить.</span>
          <button type="button" class="btn ghost small" :disabled="busy" @click="confirmDelete = false">Нет</button>
          <button type="button" class="btn danger small" :disabled="busy" @click="remove">Удалить</button>
        </template>
        <template v-else>
          <button v-if="editable && card" type="button" class="ibtn danger rm-del" data-tip="Удалить" aria-label="Удалить карточку" :disabled="busy" @click="confirmDelete = true"><UiIcon name="trash" /></button>
          <button type="button" class="btn ghost" :disabled="busy" @click="close">{{ editable ? 'Отмена' : 'Закрыть' }}</button>
          <button v-if="editable" type="submit" class="btn primary" :disabled="busy">{{ busy ? 'Сохранение…' : (card ? 'Сохранить' : 'Создать') }}</button>
        </template>
      </footer>
    </form>
  </dialog>
</template>

<script setup>
// Карточка дорожной карты: создание и правка (репетитор) или просмотр (ученик).
// open(card | null, lane) — открыть; сохранение и удаление — через действия logic.
import { computed, reactive, ref } from 'vue'
import { UiIcon } from '../../components/index.js'
import MarkdownView from '../../components/MarkdownView.vue'
import { ROADMAP_LANES, ROADMAP_LESSON_PILLS, ROADMAP_TEXT_MAX } from '../../../logic/constants/index.js'
import { addRoadmapCard, loadRoadmapOptions, removeRoadmapCard, saveRoadmapCard } from '../../../logic/actions/index.js'
import { useRoadmapStore } from '../../../logic/store/index.js'
import { quizScoreText, roadmapDate, roadmapLessonState, roadmapLessonTime } from '../../../logic/utils/index.js'

const props = defineProps({
  studentUserId: { type: Number, default: null },
  editable: { type: Boolean, default: false },
  role: { type: String, default: 'student' },
})
defineEmits(['closed'])

const store = useRoadmapStore()
const dialogRef = ref(null)
const titleId = `rm-${Math.random().toString(36).slice(2, 8)}`
const card = ref(null)
const form = reactive({ lane: 'inbox', text: '', lesson_id: 0, quiz_id: 0 })
const preview = ref(false)
const busy = ref(false)
const error = ref('')
const optionsError = ref('')
const confirmDelete = ref(false)

const options = computed(() => store.options)
const heading = computed(() => (props.editable && !card.value ? 'Новая карточка' : 'Карточка'))
const createdText = computed(() => roadmapDate(card.value?.created_at))
const laneOf = (value) => ROADMAP_LANES.find((l) => l.value === value) || ROADMAP_LANES[0]
const lessonPill = computed(() => ROADMAP_LESSON_PILLS[roadmapLessonState(card.value?.lesson)] || { pill: 'gray', label: '' })

function lessonLabel(l) {
  const pill = ROADMAP_LESSON_PILLS[l.status]
  return `${roadmapLessonTime(l.start_time)}${l.is_group ? ' · групповой' : ''}${pill ? ` · ${pill.label}` : ''}`
}
// Прикреплённый урок/тест показываем, даже если его нет в коротком списке вариантов.
const lessonChoices = computed(() => {
  const list = options.value?.lessons || []
  const own = card.value?.lesson
  return own && !list.some((l) => l.id === own.id) ? [own, ...list] : list
})
const quizChoices = computed(() => {
  const list = options.value?.quizzes || []
  const own = card.value?.quiz
  return own && !list.some((q) => q.id === own.id) ? [{ id: own.id, title: own.title }, ...list] : list
})

function open(target = null, lane = 'inbox') {
  card.value = target
  Object.assign(form, {
    lane: target?.lane || lane,
    text: target?.text || '',
    lesson_id: target?.lesson?.id || 0,
    quiz_id: target?.quiz?.id || 0,
  })
  preview.value = false
  error.value = ''
  optionsError.value = ''
  confirmDelete.value = false
  busy.value = false
  dialogRef.value?.showModal()
  if (props.editable && props.studentUserId) {
    loadRoadmapOptions(props.studentUserId).catch((e) => { optionsError.value = e.message || 'Не удалось загрузить уроки и тесты' })
  }
}
function close() {
  dialogRef.value?.close()
}

async function save() {
  if (!props.editable || busy.value) return
  busy.value = true
  error.value = ''
  try {
    if (card.value) {
      const changes = {}
      if (form.lane !== card.value.lane) changes.lane = form.lane
      if (form.text !== (card.value.text || '')) changes.text = form.text
      if (form.lesson_id !== (card.value.lesson?.id || 0)) changes.lesson_id = form.lesson_id
      if (form.quiz_id !== (card.value.quiz?.id || 0)) changes.quiz_id = form.quiz_id
      if (Object.keys(changes).length) await saveRoadmapCard(card.value.id, changes)
    } else {
      await addRoadmapCard(props.studentUserId, {
        lane: form.lane, text: form.text, lesson_id: form.lesson_id || null, quiz_id: form.quiz_id || null,
      })
    }
    close()
  } catch (e) {
    error.value = e.message || 'Не удалось сохранить карточку'
  } finally {
    busy.value = false
  }
}

async function remove() {
  busy.value = true
  error.value = ''
  try {
    await removeRoadmapCard(card.value.id)
    close()
  } catch (e) {
    error.value = e.message || 'Не удалось удалить карточку'
    confirmDelete.value = false
  } finally {
    busy.value = false
  }
}

defineExpose({ open, close })
</script>

<style scoped>
.rm-dlg { width: min(600px, calc(100vw - 32px)); max-height: calc(100vh - 32px); margin: auto; overflow: auto; }
.rm-form { display: grid; gap: 16px; }
.rm-dlg-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; }
.rm-dlg-title { display: grid; gap: 2px; }
.rm-dlg-head .ibtn { margin: -6px -8px 0 0; }
.rm-dlg-head [data-tip]::after { left: auto; right: 0; transform: translateY(-3px); }
.rm-dlg-head [data-tip]:hover::after { transform: none; }
.rm-dlg :deep(.ui-icon) { width: 17px; height: 17px; }

.rm-lanes { display: flex; flex-wrap: wrap; gap: 8px; margin: 0; padding: 0; border: 0; }
.rm-lanes legend { padding: 0; margin-bottom: 6px; font-size: 13px; font-weight: 500; color: var(--muted); }
.rm-lane-opt {
  display: inline-flex; align-items: center; gap: 8px; height: 32px; padding: 0 12px; border: 1px solid var(--line-strong);
  border-radius: 999px; color: var(--text); font-size: 13.5px; font-weight: 500; cursor: pointer;
  transition: border-color var(--t) var(--ease), background-color var(--t) var(--ease);
}
.rm-lane-opt input { position: absolute; opacity: 0; pointer-events: none; }
.rm-lane-opt:hover { border-color: var(--lane); }
.rm-lane-opt:has(input:checked) { border-color: var(--lane); background: color-mix(in srgb, var(--lane) 14%, transparent); }
.rm-lane-opt:has(input:focus-visible) { box-shadow: 0 0 0 3px var(--accent-soft); }
.rm-dot { width: 8px; height: 8px; border-radius: 50%; flex: none; background: var(--lane); }

.rm-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
@media (max-width: 560px) { .rm-grid { grid-template-columns: 1fr; } }

.rm-text-field { display: grid; gap: 6px; }
.rm-text-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.rm-label { font-size: 13px; font-weight: 500; color: var(--muted); }
.rm-seg { display: inline-flex; border: 1px solid var(--line-strong); border-radius: var(--r); overflow: hidden; }
.rm-seg button { border: 0; background: transparent; color: var(--muted); font: inherit; font-size: 13px; padding: 4px 12px; cursor: pointer; }
.rm-seg button:hover { color: var(--text); background: var(--surface-2); }
.rm-seg button.on { background: var(--accent-soft); color: var(--accent); }
/* Правка и просмотр одной высоты: окно не прыгает при переключении. */
.rm-text-field textarea { box-sizing: border-box; height: 200px; min-height: 120px; resize: vertical; }
.rm-preview { box-sizing: border-box; height: 200px; overflow: auto; padding: 12px 16px; border: 1px solid var(--line); border-radius: var(--r); }
.rm-preview--read { height: auto; max-height: 50vh; }
.rm-preview :deep(.prose) { font-size: 14.5px; line-height: 1.65; }

.rm-read-facts { display: grid; gap: 8px; margin: 0; padding: 0; list-style: none; }
.rm-read-facts li { display: grid; grid-template-columns: 72px minmax(0, 1fr); align-items: center; gap: 8px; font-size: 14px; }
.rm-read-lane, .rm-read-value { display: inline-flex; align-items: center; flex-wrap: wrap; gap: 8px; min-width: 0; }

.rm-quiz {
  display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; padding: 12px 16px; border-radius: var(--r);
  background: var(--accent-soft); font-size: 13.5px;
}
.rm-quiz > :deep(.ui-icon) { color: var(--accent); }
.rm-quiz-links { display: inline-flex; gap: 12px; margin-left: auto; }
.rm-quiz-note { flex-basis: 100%; }

.rm-actions { display: flex; align-items: center; justify-content: flex-end; gap: 8px; flex-wrap: wrap; }
.rm-del { margin-right: auto; }
.rm-del[data-tip]::after { top: auto; bottom: calc(100% + 6px); transform: translate(-50%, 3px); }
.rm-del[data-tip]:hover::after { transform: translate(-50%, 0); }
.rm-confirm { margin-right: auto; font-size: 13.5px; color: var(--danger); }
</style>
