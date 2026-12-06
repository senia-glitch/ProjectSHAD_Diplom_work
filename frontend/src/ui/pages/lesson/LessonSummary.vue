<template>
  <section class="panel summary" aria-labelledby="summary-title">
    <div class="panel-head">
      <h3 id="summary-title">Итог урока</h3>
      <span v-if="lesson.summary && !editing" class="summary-meta">
        <span v-if="updatedText" class="muted small">обновлён {{ updatedText }}</span>
        <button v-if="editable" type="button" class="ibtn" data-tip="Изменить" aria-label="Изменить итог урока" @click="startEdit"><UiIcon name="edit" /></button>
      </span>
    </div>

    <form v-if="editing" class="summary-form" @submit.prevent="save">
      <MarkdownField
        ref="fieldRef"
        v-model="draft"
        label="Текст итога"
        :maxlength="SUMMARY_MAX"
        :height="220"
        placeholder="Что прошли, что получилось, над чем поработать, что задано…"
      />
      <p v-if="error" class="error-text" role="alert">{{ error }}</p>
      <div class="summary-actions">
        <button type="button" class="btn ghost" :disabled="busy" @click="cancel">Отмена</button>
        <button type="submit" class="btn primary" :disabled="busy || !dirty">{{ busy ? 'Сохранение…' : 'Сохранить' }}</button>
      </div>
    </form>

    <div v-else-if="lesson.summary" class="summary-text"><MarkdownView :source="lesson.summary" /></div>

    <div v-else-if="editable" class="summary-empty">
      <p class="muted">Что прошли, что получилось и над чем поработать. Ученики увидят итог на странице урока и в дорожной карте.</p>
      <button type="button" class="btn ghost" @click="startEdit"><UiIcon name="edit" /> Написать итог</button>
    </div>
  </section>
</template>

<script setup>
// Итог урока: репетитор пишет и правит (Markdown), участники читают.
// Пустой текст при сохранении удаляет итог.
import { computed, nextTick, ref } from 'vue'
import { MarkdownField, UiIcon } from '../../components/index.js'
import MarkdownView from '../../components/MarkdownView.vue'
import { saveLessonSummary } from '../../../logic/actions/index.js'
import { roadmapLessonTime } from '../../../logic/utils/index.js'

const SUMMARY_MAX = 20000

const props = defineProps({
  lesson: { type: Object, required: true },
  editable: { type: Boolean, default: false },
})
const emit = defineEmits(['saved'])

const editing = ref(false)
const draft = ref('')
const busy = ref(false)
const error = ref('')
const fieldRef = ref(null)

const updatedText = computed(() => roadmapLessonTime(props.lesson.summary_updated_at))
const dirty = computed(() => draft.value.trim() !== (props.lesson.summary || '').trim())

async function startEdit() {
  draft.value = props.lesson.summary || ''
  error.value = ''
  editing.value = true
  await nextTick()
  fieldRef.value?.focus()
}

function cancel() {
  editing.value = false
  error.value = ''
}

async function save() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    const saved = await saveLessonSummary(props.lesson.lesson_id, draft.value)
    emit('saved', { summary: saved.text, summary_updated_at: saved.updated_at })
    editing.value = false
  } catch (e) {
    error.value = e.message || 'Не удалось сохранить итог'
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.summary { display: grid; gap: 12px; }
.summary .panel-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 32px; }
.summary .panel-head h3 { margin: 0; font-size: 15px; }
.summary-meta { display: inline-flex; align-items: center; gap: 8px; }
.summary-meta .ibtn { margin: -6px -6px -6px 0; }
.summary-meta [data-tip]::after { left: auto; right: 0; transform: translateY(-3px); }
.summary-meta [data-tip]:hover::after { transform: none; }
.summary-form { display: grid; gap: 12px; }
.summary-actions { display: flex; justify-content: flex-end; gap: 8px; }
.summary-text :deep(.prose) { font-size: 14.5px; line-height: 1.65; max-width: none; }
.summary-empty { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; }
.summary-empty p { margin: 0; flex: 1 1 280px; }
.summary :deep(.ui-icon) { width: 16px; height: 16px; }
</style>
