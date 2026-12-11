<template>
  <MainLayout :is-logged-in="isLoggedIn" :role="role" @logout="handleLogout">
    <PublicPage title="Политика обработки персональных данных" :subtitle="subtitle">
      <div v-if="loading" class="loading-text">Загрузка...</div>
      <div v-else-if="error" class="server-error" role="alert">{{ error }}</div>
      <section v-else-if="policy" class="card policy">
        <MarkdownView :source="policy.text" />
      </section>
    </PublicPage>
  </MainLayout>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import MainLayout from '../../blocks/layout/MainLayout.vue'
import PublicPage from '../../blocks/public/PublicPage.vue'
import MarkdownView from '../../components/MarkdownView.vue'
import { useUser, useLogout } from '../../composables/index.js'
import { loadPrivacyPolicy } from '../../../logic/actions/index.js'

const { role, isLoggedIn } = useUser()
const { handleLogout } = useLogout()
const policy = ref(null)
const loading = ref(true)
const error = ref('')

const subtitle = computed(() => {
  const p = policy.value
  if (!p) return '152-ФЗ «О персональных данных»'
  const [y, m, d] = String(p.edition_date).split('-')
  return `Редакция № ${p.version} от ${d}.${m}.${y}`
})

onMounted(async () => {
  document.title = 'Политика обработки персональных данных · SHAD'
  try {
    policy.value = await loadPrivacyPolicy()
  } catch (e) {
    error.value = e.message || 'Не удалось загрузить политику'
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.policy { max-width: 860px; }
</style>
