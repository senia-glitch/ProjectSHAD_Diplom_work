<template>
  <dialog ref="dialogRef" class="dlg rm-dlg" data-onb="card-editor" :aria-labelledby="titleId" @close="$emit('closed')">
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

        <div class="rm-hw" :class="{ on: form.is_homework }">
          <label class="rm-switch">
            <input v-model="form.is_homework" type="checkbox">
            <span class="rm-switch-track" aria-hidden="true"></span>
            <span><b>Домашнее задание</b><small class="hint">Ученик увидит его в списке заданий и сможет отметить выполненным</small></span>
          </label>
          <label v-if="form.is_homework" class="rm-due">Срок
            <input v-model="form.due_date" type="date">
          </label>
          <div v-if="form.is_homework && card?.homework?.done_at" class="rm-hw-done">
            <span class="pill pill-green">выполнено {{ doneText }}</span>
            <span v-if="card.homework.note" class="rm-hw-note">«{{ card.homework.note }}»</span>
            <label class="rm-check"><input v-model="form.reset_done" type="checkbox"> Вернуть на доработку</label>
          </div>
        </div>

        <MarkdownField
          ref="fieldRef"
          v-model="form.text"
          :label="form.is_homework ? 'Задание' : 'Текст'"
          :maxlength="ROADMAP_TEXT_MAX"
          :placeholder="form.is_homework ? 'Что сделать: задачи, страницы, ссылки на материалы…' : 'Что прошли, что задано, на что обратить внимание…'"
        />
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

        <div v-if="card.homework" class="rm-hw rm-hw--read" :class="`rm-hw--${hwState}`">
          <div class="rm-hw-row">
            <UiIcon name="pin" />
            <b>Домашнее задание</b>
            <span v-if="card.homework.due_date" class="muted">{{ dueText }}</span>
            <span class="pill" :class="`pill-${hwPill.pill}`">{{ hwState === 'done' ? `выполнено ${doneText}` : hwPill.label }}</span>
          </div>
          <template v-if="hwState === 'done'">
            <p v-if="card.homework.note" class="rm-hw-note">Ваш комментарий: «{{ card.homework.note }}»</p>
            <div v-if="canMark" class="rm-hw-actions">
              <button type="button" class="btn ghost small" :disabled="busy" @click="unmark">Снять отметку</button>
            </div>
          </template>
          <template v-else-if="canMark">
            <textarea
              v-model="doneNote"
              class="rm-hw-input"
              rows="2"
              :maxlength="HOMEWORK_NOTE_MAX"
              aria-label="Комментарий к выполненному заданию"
              placeholder="Комментарий или ссылка на работу (необязательно)"
            ></textarea>
            <div class="rm-hw-actions">
              <button type="button" class="btn primary small" data-onb="homework-done" :disabled="busy" @click="mark"><UiIcon name="check" /> Выполнил</button>
            </div>
          </template>
        </div>
      </template>

      <section v-if="card?.lesson?.summary" class="rm-summary" aria-label="Итог урока">
        <div class="rm-summary-head">
          <b>Итог урока</b>
          <router-link :to="`/lessons/${card.lesson.id}`" class="small">{{ role === 'tutor' ? 'Изменить на странице урока' : 'Страница урока' }}</router-link>
        </div>
        <MarkdownView :source="card.lesson.summary" />
      </section>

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
import { useOnboarding } from '../../composables/index.js'
import { MarkdownField, UiIcon } from '../../components/index.js'
import MarkdownView from '../../components/MarkdownView.vue'
import {
  HOMEWORK_NOTE_MAX, HOMEWORK_PILLS, ROADMAP_LANES, ROADMAP_LESSON_PILLS, ROADMAP_TEXT_MAX,
} from '../../../logic/constants/index.js'
import {
  addRoadmapCard, loadRoadmapOptions, markHomeworkDone, removeRoadmapCard, saveRoadmapCard, unmarkHomeworkDone,
} from '../../../logic/actions/index.js'
import { useRoadmapStore } from '../../../logic/store/index.js'
import {
  homeworkDueText, homeworkState, quizScoreText, roadmapDate, roadmapLessonState, roadmapLessonTime, userNowIso,
} from '../../../logic/utils/index.js'

const props = defineProps({
  studentUserId: { type: Number, default: null },
  editable: { type: Boolean, default: false },
  role: { type: String, default: 'student' },
  // Ученик может отмечать ДЗ (связь с репетитором действует).
  canMark: { type: Boolean, default: false },
})
defineEmits(['closed'])

const store = useRoadmapStore()
const dialogRef = ref(null)
const titleId = `rm-${Math.random().toString(36).slice(2, 8)}`
const card = ref(null)
const form = reactive({ lane: 'inbox', text: '', lesson_id: 0, quiz_id: 0, is_homework: false, due_date: '', reset_done: false })
const fieldRef = ref(null)
const doneNote = ref('')
const busy = ref(false)
const error = ref('')
const optionsError = ref('')
const confirmDelete = ref(false)

const options = computed(() => store.options)
const heading = computed(() => {
  const homework = props.editable ? form.is_homework : !!card.value?.homework
  if (props.editable && !card.value) return homework ? 'Новое задание' : 'Новая карточка'
  return homework ? 'Домашнее задание' : 'Карточка'
})
const createdText = computed(() => roadmapDate(card.value?.created_at))
const laneOf = (value) => ROADMAP_LANES.find((l) => l.value === value) || ROADMAP_LANES[0]
const hwState = computed(() => homeworkState(card.value?.homework, userNowIso()))
const hwPill = computed(() => HOMEWORK_PILLS[hwState.value] || HOMEWORK_PILLS.open)
const dueText = computed(() => homeworkDueText(card.value?.homework?.due_date))
const doneText = computed(() => roadmapLessonTime(card.value?.homework?.done_at))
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

function open(target = null, lane = 'inbox', { homework = false } = {}) {
  card.value = target
  Object.assign(form, {
    lane: target?.lane || lane,
    text: target?.text || '',
    lesson_id: target?.lesson?.id || 0,
    quiz_id: target?.quiz?.id || 0,
    is_homework: target ? !!target.homework : homework,
    due_date: target?.homework?.due_date || '',
    reset_done: false,
  })
  doneNote.value = ''
  fieldRef.value?.reset()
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
      if (form.is_homework !== !!card.value.homework) changes.is_homework = form.is_homework
      if (form.is_homework && form.due_date !== (card.value.homework?.due_date || '')) changes.due_date = form.due_date || ''
      if (form.is_homework && form.reset_done) changes.reset_done = true
      if (Object.keys(changes).length) await saveRoadmapCard(card.value.id, changes)
    } else {
      await addRoadmapCard(props.studentUserId, {
        lane: form.lane,
        text: form.text,
        lesson_id: form.lesson_id || null,
        quiz_id: form.quiz_id || null,
        is_homework: form.is_homework,
        due_date: form.is_homework && form.due_date ? form.due_date : null,
      })
    }
    useOnboarding().signal('roadmap:card-saved')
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

// Отметка ученика «выполнил» и её снятие.
async function mark() {
  busy.value = true
  error.value = ''
  try {
    card.value = await markHomeworkDone(card.value.id, doneNote.value)
    useOnboarding().signal('roadmap:homework-done')
  } catch (e) {
    error.value = e.message || 'Не удалось отметить задание'
  } finally {
    busy.value = false
  }
}
async function unmark() {
  busy.value = true
  error.value = ''
  try {
    card.value = await unmarkHomeworkDone(card.value.id)
    doneNote.value = ''
  } catch (e) {
    error.value = e.message || 'Не удалось снять отметку'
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

.rm-preview { box-sizing: border-box; max-height: 50vh; overflow: auto; padding: 12px 16px; border: 1px solid var(--line); border-radius: var(--r); }

/* Домашнее задание: переключатель и срок (репетитор), состояние и отметка (ученик). */
.rm-hw {
  display: flex; flex-wrap: wrap; align-items: center; gap: 12px 16px; padding: 12px 16px;
  border: 1px solid var(--line); border-radius: var(--r); transition: border-color var(--t) var(--ease), background-color var(--t) var(--ease);
}
.rm-hw.on { border-color: color-mix(in srgb, var(--accent) 45%, var(--line)); background: var(--accent-soft); }
.rm-switch { position: relative; display: flex; align-items: center; gap: 12px; flex: 1 1 260px; cursor: pointer; }
.rm-switch input { position: absolute; opacity: 0; pointer-events: none; }
.rm-switch b { display: block; font-size: 14px; font-weight: 600; }
.rm-switch small { display: block; }
.rm-switch-track {
  position: relative; flex: none; width: 36px; height: 20px; border-radius: 999px; background: var(--line-strong);
  transition: background-color var(--t) var(--ease);
}
.rm-switch-track::after {
  content: ''; position: absolute; top: 2px; left: 2px; width: 16px; height: 16px; border-radius: 50%;
  background: #fff; box-shadow: var(--shadow-sm); transition: transform var(--t) var(--ease);
}
.rm-switch input:checked + .rm-switch-track { background: var(--accent); }
.rm-switch input:checked + .rm-switch-track::after { transform: translateX(16px); }
.rm-switch input:focus-visible + .rm-switch-track { box-shadow: 0 0 0 3px var(--accent-soft); }
.rm-due { display: grid; gap: 4px; font-size: 13px; font-weight: 500; color: var(--muted); }
.rm-due input { min-width: 160px; }
.rm-hw-done { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; flex-basis: 100%; font-size: 13.5px; }
.rm-hw-note { margin: 0; font-size: 13.5px; color: var(--text); overflow-wrap: anywhere; }
.rm-check { display: inline-flex; align-items: center; gap: 6px; margin-left: auto; font-size: 13.5px; cursor: pointer; }

.rm-hw--read { display: grid; gap: 10px; }
.rm-hw--read.rm-hw--overdue { border-color: color-mix(in srgb, var(--danger) 50%, var(--line)); }
.rm-hw--read.rm-hw--done { border-color: color-mix(in srgb, var(--ok) 45%, var(--line)); }
.rm-hw-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; font-size: 14px; }
.rm-hw-row > :deep(.ui-icon) { color: var(--accent); }
.rm-hw-row .pill { margin-left: auto; }
.rm-hw-input { box-sizing: border-box; width: 100%; resize: vertical; min-height: 56px; }
.rm-hw-actions { display: flex; justify-content: flex-end; gap: 8px; }

.rm-summary { display: grid; gap: 8px; padding: 12px 16px; border-radius: var(--r); background: var(--surface-2); }
.rm-summary-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; font-size: 14px; }
.rm-summary :deep(.prose) { font-size: 14px; line-height: 1.6; max-width: none; }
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
