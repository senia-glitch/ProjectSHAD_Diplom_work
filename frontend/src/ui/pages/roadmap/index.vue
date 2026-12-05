<template>
  <MainLayout :is-logged-in="isLoggedIn" :role="role" @logout="handleLogout">
    <div class="roadmap-page">
      <div class="page-header">
        <div class="page-title-row">
          <router-link v-if="role === 'tutor'" to="/students" class="rm-back">← Ученики</router-link>
          <h1 class="page-title">{{ title }}</h1>
        </div>
        <p class="page-desc">
          {{ role === 'tutor' ? 'Путь ученика: уроки, тесты и заметки по дорожкам от «Входящих» до «Пройдено».' : 'Ваш путь у репетитора: уроки, тесты и заметки по дорожкам.' }}
        </p>
      </div>

      <!-- Ученик: репетиторы с картами -->
      <template v-if="role === 'student'">
        <div v-if="partnersError" class="rm-msg rm-msg--err">{{ partnersError }}</div>
        <div v-else-if="partnersLoading && !partners.length" class="rm-msg">Загрузка…</div>
        <p v-else-if="!partners.length" class="rm-msg">Карта появится, когда вы свяжетесь с репетитором.</p>
        <nav v-else-if="partners.length > 1" class="rm-partners" aria-label="Репетиторы">
          <router-link
            v-for="p in partners"
            :key="p.tutor.user_id"
            :to="`/roadmap/${p.tutor.user_id}`"
            class="rm-partner"
            :aria-current="p.tutor.user_id === partnerId ? 'page' : null"
          >
            <UserAvatar :src="p.tutor.avatar" :name="p.tutor.name" :size="28" />
            <span>{{ p.tutor.name }}</span>
            <small>{{ p.cards }}</small>
          </router-link>
        </nav>
      </template>

      <RoadmapBoard v-if="partnerId" :key="`${role}:${partnerId}`" :mode="role === 'tutor' ? 'tutor' : 'student'" :partner-id="partnerId" />
    </div>
  </MainLayout>
</template>

<script setup>
// Дорожная карта на всю страницу.
// Репетитор: /roadmap/students/:studentId — карта ученика. Ученик: /roadmap[/:tutorId] — карта у репетитора.
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import MainLayout from '../../blocks/layout/MainLayout.vue'
import { UserAvatar } from '../../components/index.js'
import { useLogout, useUser } from '../../composables/index.js'
import { loadRoadmapPartners } from '../../../logic/actions/index.js'
import { useRoadmapStore } from '../../../logic/store/index.js'
import RoadmapBoard from './RoadmapBoard.vue'

const route = useRoute()
const router = useRouter()
const { role, isLoggedIn } = useUser()
const { handleLogout } = useLogout()
const store = useRoadmapStore()
const partnersLoading = ref(false)
const partnersError = ref('')

const partners = computed(() => store.partners)
const partnerId = computed(() => {
  const raw = role.value === 'tutor' ? route.params.studentId : route.params.tutorId
  return raw ? Number(raw) : null
})
const title = computed(() => {
  if (role.value === 'tutor') return store.map?.student?.name ? `Дорожная карта: ${store.map.student.name}` : 'Дорожная карта'
  return 'Дорожная карта'
})

async function loadPartners() {
  if (role.value !== 'student') return
  partnersLoading.value = true
  partnersError.value = ''
  try {
    const items = await loadRoadmapPartners()
    // Без выбранного репетитора открываем первую карту.
    if (!route.params.tutorId && items.length) router.replace(`/roadmap/${items[0].tutor.user_id}`)
  } catch (e) {
    partnersError.value = e.message || 'Не удалось загрузить репетиторов'
  } finally {
    partnersLoading.value = false
  }
}

onMounted(loadPartners)
watch(() => route.params.tutorId, (id) => { if (!id) loadPartners() })
</script>

<style scoped>
.roadmap-page { max-width: 1280px; }
.rm-back { font-size: 14px; color: var(--muted); text-decoration: none; }
.rm-back:hover { color: var(--text); }
.rm-msg { color: var(--muted); padding: 12px 0; margin: 0; }
.rm-msg--err { color: var(--danger); }
.rm-partners { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }
.rm-partner {
  display: inline-flex; align-items: center; gap: 8px; padding: 4px 12px 4px 4px; border: 1px solid var(--line);
  border-radius: var(--radius-full); color: var(--text); text-decoration: none; font-size: 14px;
}
.rm-partner small { color: var(--muted); }
.rm-partner[aria-current='page'] { border-color: var(--accent); background: var(--accent-soft); }
</style>
