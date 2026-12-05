<template>
  <dialog ref="dialogRef" class="rm-dialog" :aria-labelledby="titleId" @close="$emit('closed')">
    <form method="dialog" class="rm-form" @submit.prevent="save">
      <header class="rm-dialog-head">
        <h2 :id="titleId">{{ heading }}</h2>
        <span v-if="card" class="rm-dialog-date">создана {{ createdText }}</span>
      </header>

      <template v-if="editable">
        <div class="rm-row">
          <label class="rm-field">
            <span>Дорожка</span>
            <select v-model="form.lane">
              <option v-for="l in ROADMAP_LANES" :key="l.value" :value="l.value">{{ l.label }} — {{ l.hint.toLowerCase() }}</option>
            </select>
          </label>
        </div>
        <div class="rm-row rm-row--2">
          <label class="rm-field">
            <span>Урок</span>
            <select v-model="form.lesson_id" :disabled="!options">
              <option :value="0">Без урока</option>
              <option v-for="l in lessonChoices" :key="l.id" :value="l.id">{{ lessonLabel(l) }}</option>
            </select>
          </label>
          <label class="rm-field">
            <span>Тест</span>
            <select v-model="form.quiz_id" :disabled="!options">
              <option :value="0">Без теста</option>
              <option v-for="q in quizChoices" :key="q.id" :value="q.id">{{ q.title }}</option>
            </select>
          </label>
        </div>
        <p v-if="optionsError" class="rm-err">{{ optionsError }}</p>

        <div class="rm-field">
          <div class="rm-tabs" role="tablist" aria-label="Текст карточки">
            <button type="button" role="tab" :aria-selected="!preview" :class="{ active: !preview }" @click="preview = false">Текст</button>
            <button type="button" role="tab" :aria-selected="preview" :class="{ active: preview }" @click="preview = true">Просмотр</button>
            <span class="rm-hint">Markdown: **жирный**, # заголовок, - список, [ссылка](https://…)</span>
          </div>
          <textarea v-if="!preview" v-model="form.text" rows="9" :maxlength="ROADMAP_TEXT_MAX" placeholder="Что прошли, что задано, на что обратить внимание…"></textarea>
          <div v-else class="pp rm-preview">
            <MarkdownView v-if="form.text.trim()" :source="form.text" />
            <p v-else class="rm-muted">Текста пока нет</p>
          </div>
        </div>
      </template>

      <template v-else-if="card">
        <dl class="rm-facts">
          <div><dt>Дорожка</dt><dd><span class="rm-dot" :style="{ background: laneOf(card.lane).color }"></span>{{ laneOf(card.lane).label }}</dd></div>
          <div v-if="card.lesson"><dt>Урок</dt><dd><router-link :to="`/lessons/${card.lesson.id}`">{{ lessonLabel(card.lesson) }}</router-link></dd></div>
          <div v-if="card.quiz"><dt>Тест</dt><dd>{{ card.quiz.title }}</dd></div>
        </dl>
        <div class="pp rm-preview rm-preview--read">
          <MarkdownView v-if="card.text" :source="card.text" />
          <p v-else class="rm-muted">Без описания</p>
        </div>
      </template>

      <div v-if="card?.quiz" class="rm-quiz">
        <template v-if="card.quiz.last_result">
          Последний результат: <b>{{ quizScoreText(card.quiz.last_result) }}</b>
          <span v-if="card.quiz.last_result.grade"> · {{ card.quiz.last_result.grade }}</span>
          <router-link :to="`/testing/results/${card.quiz.last_result.attempt_id}`">Подробнее</router-link>
        </template>
        <template v-else>Тест ещё не пройден.</template>
        <router-link v-if="role === 'student' && card.quiz.available" :to="`/testing/take/${card.quiz.id}`">Пройти тест</router-link>
        <router-link v-else-if="role === 'tutor'" :to="`/testing/${card.quiz.id}`">Открыть тест</router-link>
        <span v-if="role === 'tutor' && !card.quiz.available" class="rm-muted">Ученику доступ к тесту не открыт — откройте его в разделе «Тесты».</span>
      </div>

      <p v-if="error" class="rm-err" role="alert">{{ error }}</p>

      <footer class="rm-actions">
        <button v-if="editable && card" type="button" class="btn btn--dan btn--sm rm-del" :disabled="busy" @click="remove">
          {{ confirmDelete ? 'Точно удалить?' : 'Удалить' }}
        </button>
        <button type="button" class="btn btn--gry btn--sm" :disabled="busy" @click="close">{{ editable ? 'Отмена' : 'Закрыть' }}</button>
        <button v-if="editable" type="submit" class="btn btn--pri btn--sm" :disabled="busy">{{ busy ? 'Сохранение…' : (card ? 'Сохранить' : 'Создать') }}</button>
      </footer>
    </form>
  </dialog>
</template>

<script setup>
// Карточка дорожной карты: создание и правка (репетитор) или просмотр (ученик).
// open(card | null, lane) — открыть; сохранение и удаление — через действия logic.
import { computed, reactive, ref } from 'vue'
import MarkdownView from '../../components/MarkdownView.vue'
import { ROADMAP_LANES, ROADMAP_TEXT_MAX, LESSON_STATUSES } from '../../../logic/constants/index.js'
import { addRoadmapCard, loadRoadmapOptions, removeRoadmapCard, saveRoadmapCard } from '../../../logic/actions/index.js'
import { useRoadmapStore } from '../../../logic/store/index.js'
import { fmtDateTime, quizScoreText, toDateStr } from '../../../logic/utils/index.js'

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
const heading = computed(() => (props.editable ? (card.value ? 'Карточка' : 'Новая карточка') : 'Карточка'))
const createdText = computed(() => toDateStr(card.value?.created_at).split('-').reverse().join('.'))
const laneOf = (value) => ROADMAP_LANES.find((l) => l.value === value) || ROADMAP_LANES[0]

function lessonLabel(l) {
  const status = LESSON_STATUSES.find((s) => s.value === l.status)?.label || l.status || ''
  return `${fmtDateTime(l.start_time)}${l.is_group ? ' · групповой' : ''} · ${status.toLowerCase()}`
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
  preview.value = !props.editable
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
  if (!confirmDelete.value) {
    confirmDelete.value = true
    return
  }
  busy.value = true
  error.value = ''
  try {
    await removeRoadmapCard(card.value.id)
    close()
  } catch (e) {
    error.value = e.message || 'Не удалось удалить карточку'
  } finally {
    busy.value = false
  }
}

defineExpose({ open, close })
</script>

<style scoped>
.rm-dialog {
  margin: auto; width: min(640px, calc(100vw - 24px)); max-height: calc(100vh - 32px); padding: 20px;
  border: 1px solid var(--line); border-radius: var(--r-lg); background: var(--surface); color: var(--text);
}
.rm-dialog::backdrop { background: var(--overlay); }
.rm-form { display: grid; gap: 14px; }
.rm-dialog-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; }
.rm-dialog-head h2 { margin: 0; font-size: 18px; }
.rm-dialog-date { font-size: 13px; color: var(--muted); }
.rm-row { display: grid; gap: 12px; }
.rm-row--2 { grid-template-columns: 1fr 1fr; }
@media (max-width: 560px) { .rm-row--2 { grid-template-columns: 1fr; } }
.rm-field { display: grid; gap: 6px; font-size: 13px; color: var(--muted); min-width: 0; }
.rm-field select, .rm-field textarea { width: 100%; font: inherit; font-size: 14px; color: var(--text); }
.rm-field textarea { resize: vertical; min-height: 160px; }
.rm-tabs { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; }
.rm-tabs button {
  border: 0; background: none; color: var(--muted); font: inherit; font-size: 13px; padding: 4px 10px;
  border-radius: 6px; cursor: pointer;
}
.rm-tabs button.active { background: var(--accent-soft); color: var(--text); }
.rm-hint { margin-left: auto; font-size: 12px; color: var(--muted); }
.rm-preview { min-height: 120px; max-height: 50vh; overflow: auto; padding: 10px 12px; border: 1px solid var(--line); border-radius: var(--r); }
.rm-preview--read { max-height: 55vh; }
.rm-facts { display: grid; gap: 6px; margin: 0; font-size: 14px; }
.rm-facts div { display: flex; gap: 10px; }
.rm-facts dt { width: 72px; color: var(--muted); flex: none; }
.rm-facts dd { margin: 0; display: flex; align-items: center; gap: 6px; min-width: 0; }
.rm-dot { width: 8px; height: 8px; border-radius: 50%; flex: none; }
.rm-quiz { display: flex; flex-wrap: wrap; gap: 6px 12px; align-items: baseline; font-size: 13px; padding: 8px 12px; border-radius: var(--r); background: var(--accent-soft); }
.rm-muted { color: var(--muted); }
.rm-err { margin: 0; color: var(--danger); font-size: 13px; }
.rm-actions { display: flex; justify-content: flex-end; gap: 8px; }
.rm-del { margin-right: auto; }
</style>
