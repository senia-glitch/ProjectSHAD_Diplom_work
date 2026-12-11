<template>
  <section class="panel stack-sm" :data-onb-post="item.key">
    <div class="head">
      <div>
        <h3>{{ item.title }}</h3>
        <p class="muted small">{{ ROLES[item.role] || item.role }} · {{ item.summary }}</p>
      </div>
      <span class="chip" :class="{ 'chip--on': item.post }">{{ item.post ? 'Пост опубликован' : 'Без поста' }}</span>
    </div>
    <div class="grid">
      <label class="field">Текст (Markdown): пояснение и видео-урок
        <span ref="toolbarSlot"></span>
        <textarea ref="area" v-model="body" rows="9" maxlength="20000" :aria-label="`Пост к сценарию «${item.title}»`"
          placeholder="Например: короткое пояснение и строка ![Видео-урок](https://rutube.ru/video/…)"></textarea>
      </label>
      <div class="preview" aria-label="Предпросмотр">
        <div class="muted small">Предпросмотр — так пост увидят в справке «?» и в подсказке</div>
        <MarkdownView v-if="body.trim()" :source="body" />
        <p v-else class="muted small">Пусто: пользователи увидят только шаги сценария.</p>
      </div>
    </div>
    <div class="row actions">
      <button type="button" class="btn primary" :disabled="busy || !changed" @click="save">{{ busy ? 'Сохранение…' : 'Сохранить' }}</button>
      <span v-if="item.updated_at" class="muted small">Изменён {{ formatLocalDateTime(item.updated_at) }}</span>
    </div>
    <div v-if="error" class="notice error" role="alert">{{ error }}</div>
  </section>
</template>

<script setup>
// Пост владельца к сценарию онбординга: Markdown как в блоге (ссылка на видео встраивается плеером).
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import MarkdownView from '../../components/MarkdownView.vue'
import { formatLocalDateTime } from './adminFormat.js'
import { saveAdminOnboardingPost } from '../../../logic/actions/index.js'
import { mdToolbar, toast } from '../../legacy/testing/kit.js'

const props = defineProps({ item: { type: Object, required: true } })
const emit = defineEmits(['saved'])
const ROLES = { tutor: 'Репетитор', student: 'Ученик' }

const body = ref(props.item.post || '')
const busy = ref(false)
const error = ref('')
const area = ref(null)
const toolbarSlot = ref(null)
const changed = computed(() => body.value.trim() !== (props.item.post || ''))

watch(() => props.item.post, (v) => { body.value = v || '' })
watch(body, () => { error.value = '' })

async function save() {
  busy.value = true
  error.value = ''
  try {
    const saved = await saveAdminOnboardingPost(props.item.key, body.value)
    emit('saved', saved)
    toast(saved.post ? 'Пост к сценарию сохранён' : 'Пост к сценарию убран')
  } catch (e) {
    error.value = e.message || 'Не удалось сохранить пост'
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  await nextTick()
  if (area.value && toolbarSlot.value) {
    // Панель Markdown вставляет разметку в textarea и генерирует input.
    toolbarSlot.value.replaceWith(mdToolbar(area.value))
    area.value.addEventListener('input', () => { body.value = area.value.value })
  }
})
</script>

<style scoped>
.head { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; }
.head h3 { margin: 0; font-size: 15px; }
.small { font-size: 12px; margin: 2px 0 0; }
.chip { flex: none; font-size: 11px; padding: 3px 8px; border-radius: 999px; border: 1px solid var(--line); color: var(--muted); }
.chip--on { color: var(--success, #2ea043); border-color: currentColor; }
.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.field { display: flex; flex-direction: column; gap: 6px; }
.field textarea { width: 100%; font-family: inherit; resize: vertical; }
.preview { border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px; min-height: 120px; overflow: auto; }
.actions { gap: 12px; align-items: center; flex-wrap: wrap; }
@media (max-width: 860px) { .grid { grid-template-columns: 1fr; } }
</style>
