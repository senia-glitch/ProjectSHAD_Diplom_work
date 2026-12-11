<template>
  <AdminShell title="Онбординг" lead="Сквозные сценарии-подсказки по блокам системы. К каждому можно добавить пост: пояснение и видео-урок.">
    <div v-if="loading" class="muted">Загрузка…</div>
    <div v-else-if="error" class="notice error" role="alert">{{ error }}</div>
    <template v-else>
      <div v-for="group in groups" :key="group.block" class="group">
        <h2 class="group-title">{{ group.title }}</h2>
        <OnboardingPostEditor v-for="item in group.items" :key="item.key" :item="item" @saved="apply" />
      </div>
      <p v-if="!groups.length" class="muted">Сценариев пока нет.</p>
    </template>
  </AdminShell>
</template>

<script setup>
// Шаги сценариев задаёт код (они привязаны к интерфейсу); владелец пишет к сценарию пост.
import { computed, onMounted, ref } from 'vue'
import AdminShell from './AdminShell.vue'
import OnboardingPostEditor from './OnboardingPostEditor.vue'
import { loadAdminOnboarding } from '../../../logic/actions/index.js'

const items = ref([])
const loading = ref(true)
const error = ref('')

const groups = computed(() => {
  const out = []
  for (const item of items.value) {
    let g = out.find((x) => x.block === item.block)
    if (!g) out.push((g = { block: item.block, title: item.block_title, items: [] }))
    g.items.push(item)
  }
  return out
})

function apply(saved) {
  items.value = items.value.map((i) => (i.key === saved.key ? saved : i))
}

onMounted(async () => {
  document.title = 'Онбординг · SHAD'
  try {
    items.value = await loadAdminOnboarding()
  } catch (e) {
    error.value = e.message || 'Не удалось загрузить сценарии'
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.group { margin-bottom: 20px; }
.group-title { font-size: 13px; text-transform: uppercase; letter-spacing: .5px; color: var(--muted); margin: 0 0 8px; }
</style>
