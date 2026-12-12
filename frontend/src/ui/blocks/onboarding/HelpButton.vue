<template>
  <button type="button" class="help-btn" title="Подсказки по разделу" aria-label="Подсказки по разделу" data-onb-help-btn @click="open = true">?</button>
  <BlockHelp v-if="open" :block="block" :title="title" :tour="tour" @close="open = false" @tour="open = false; emit('tour')" />
</template>

<script setup>
// Кнопка «?» раздела: справка блока со сценариями; обзор страницы — если у неё есть тур.
import { ref } from 'vue'
import BlockHelp from './BlockHelp.vue'
import { BLOCKS } from '../../composables/onboardingCatalog.js'

const props = defineProps({
  block: { type: String, required: true },
  tour: { type: Boolean, default: false },
})
const emit = defineEmits(['tour'])
const open = ref(false)
const title = BLOCKS[props.block]?.title || ''
</script>
