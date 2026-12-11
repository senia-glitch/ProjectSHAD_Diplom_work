<template>
  <span class="user-avatar" :style="{ '--ua-size': `${size}px` }" aria-hidden="true">
    <span>{{ letter }}</span>
    <img
      v-if="url && !failed"
      :class="{ loaded }"
      :src="url"
      alt=""
      loading="lazy"
      referrerpolicy="no-referrer"
      @load="loaded = true"
      @error="failed = true"
    />
  </span>
</template>

<script setup>
// Аватар пользователя: фото по внешней ссылке. Первая буква имени видна всегда,
// пока фото не загрузилось: без фото, во время загрузки, при ошибке или зависшей ссылке.
import { computed, ref, watch } from 'vue'
import { safeUrl } from '../../logic/utils/index.js'

const props = defineProps({
  src: { type: String, default: '' },
  name: { type: String, default: '' },
  size: { type: Number, default: 36 },
})
const failed = ref(false)
const loaded = ref(false)
const url = computed(() => safeUrl(props.src || '') || '')
const letter = computed(() => (props.name || '?').trim().slice(0, 1).toUpperCase() || '?')
watch(() => props.src, () => {
  failed.value = false
  loaded.value = false
})
</script>

<style scoped>
.user-avatar {
  position: relative;
  width: var(--ua-size); height: var(--ua-size); flex: none; display: inline-grid; place-items: center;
  border-radius: 50%; overflow: hidden; background: var(--accent-soft); color: var(--accent);
  font-weight: 600; font-size: calc(var(--ua-size) * .42); line-height: 1;
}
.user-avatar img {
  position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; display: block;
  opacity: 0; transition: opacity .15s;
}
.user-avatar img.loaded { opacity: 1; }
</style>
