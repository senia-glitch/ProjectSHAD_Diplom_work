<template>
  <div class="md-field" :style="{ '--md-h': `${height}px` }">
    <div class="md-head">
      <span :id="labelId" class="md-label">{{ label }}</span>
      <div class="md-seg" role="tablist" :aria-labelledby="labelId">
        <button type="button" role="tab" :aria-selected="!preview" :class="{ on: !preview }" @click="preview = false">Правка</button>
        <button type="button" role="tab" :aria-selected="preview" :class="{ on: preview }" @click="preview = true">Просмотр</button>
      </div>
    </div>
    <textarea
      v-if="!preview"
      ref="areaRef"
      :value="modelValue"
      :maxlength="maxlength || null"
      :aria-labelledby="labelId"
      :placeholder="placeholder"
      @input="$emit('update:modelValue', $event.target.value)"
    ></textarea>
    <div v-else class="md-preview">
      <MarkdownView v-if="modelValue.trim()" :source="modelValue" />
      <p v-else class="muted">Текста пока нет</p>
    </div>
    <span class="hint">Markdown: **жирный**, # заголовок, - список, [ссылка](https://…), картинка или видео — ![](https://…)</span>
  </div>
</template>

<script setup>
// Поле Markdown с переключателем «Правка / Просмотр» одной высоты (окно не прыгает).
// Общее для карточки дорожной карты и итога урока.
import { ref } from 'vue'
import MarkdownView from './MarkdownView.vue'

defineProps({
  modelValue: { type: String, default: '' },
  label: { type: String, default: 'Текст' },
  placeholder: { type: String, default: '' },
  maxlength: { type: Number, default: 0 },
  height: { type: Number, default: 200 },
})
defineEmits(['update:modelValue'])

const labelId = `md-${Math.random().toString(36).slice(2, 8)}`
const preview = ref(false)
const areaRef = ref(null)

defineExpose({
  reset() { preview.value = false },
  focus() { preview.value = false; requestAnimationFrame(() => areaRef.value?.focus()) },
})
</script>

<style scoped>
.md-field { display: grid; gap: 6px; }
.md-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.md-label { font-size: 13px; font-weight: 500; color: var(--muted); }
.md-seg { display: inline-flex; border: 1px solid var(--line-strong); border-radius: var(--r); overflow: hidden; }
.md-seg button { border: 0; background: transparent; color: var(--muted); font: inherit; font-size: 13px; padding: 4px 12px; cursor: pointer; }
.md-seg button:hover { color: var(--text); background: var(--surface-2); }
.md-seg button.on { background: var(--accent-soft); color: var(--accent); }
.md-seg button:focus-visible { outline: 2px solid var(--accent); outline-offset: -2px; }
textarea { box-sizing: border-box; width: 100%; height: var(--md-h); min-height: 120px; resize: vertical; }
.md-preview { box-sizing: border-box; height: var(--md-h); overflow: auto; padding: 12px 16px; border: 1px solid var(--line); border-radius: var(--r); }
.md-preview :deep(.prose) { font-size: 14.5px; line-height: 1.65; }
</style>
