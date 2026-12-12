<template>
  <MainLayout :is-logged-in="isLoggedIn" :role="role" @logout="handleLogout">
    <div class="pp roadmap-page">
      <div class="page-head">
        <router-link v-if="role === 'tutor'" to="/students" class="rm-crumb"><UiIcon name="arrowLeft" /> Ученики</router-link>
        <div class="title-with-help"><h1>{{ title }}</h1><HelpButton block="roadmap" /></div>
        <p class="lead">
          {{ role === 'tutor'
            ? 'Путь ученика по шагам: уроки, задания, тесты и заметки на дорожках от «Входящих» до «Пройдено».'
            : 'Ваш путь у репетитора по шагам: уроки, задания, тесты и заметки на дорожках от «Входящих» до «Пройдено».' }}
        </p>
      </div>

      <!-- Ученик: задания у всех репетиторов и выбор репетитора, если их несколько -->
      <GuideOffer block="roadmap" />
      <template v-if="role === 'student'">
        <HomeworkList />
        <div v-if="partnersError" class="notice error" role="alert">{{ partnersError }}</div>
        <div v-else-if="!partnersLoaded" class="skeleton" aria-hidden="true"></div>
        <div v-else-if="!partners.length" class="empty"><p class="muted">Карта появится, когда вы свяжетесь с репетитором.</p></div>
        <nav v-else-if="partners.length > 1" class="rm-partners" aria-label="Репетиторы">
          <router-link
            v-for="p in partners"
            :key="p.tutor.user_id"
            :to="`/roadmap/${p.tutor.user_id}`"
            class="rm-partner"
            :aria-current="p.tutor.user_id === partnerId ? 'page' : null"
          >
            <UserAvatar :src="p.tutor.avatar" :name="p.tutor.name" :size="24" />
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
import { UiIcon, UserAvatar } from '../../components/index.js'
import { useLogout, useUser } from '../../composables/index.js'
import { loadRoadmapPartners } from '../../../logic/actions/index.js'
import { useRoadmapStore } from '../../../logic/store/index.js'
import RoadmapBoard from './RoadmapBoard.vue'
import HomeworkList from './HomeworkList.vue'
import HelpButton from '../../blocks/onboarding/HelpButton.vue'
import GuideOffer from '../../blocks/onboarding/GuideOffer.vue'

const route = useRoute()
const router = useRouter()
const { role, isLoggedIn } = useUser()
const { handleLogout } = useLogout()
const store = useRoadmapStore()
const partnersLoaded = ref(false)
const partnersError = ref('')

const partners = computed(() => store.partners)
const partnerId = computed(() => {
  const raw = role.value === 'tutor' ? route.params.studentId : route.params.tutorId
  return raw ? Number(raw) : null
})
const title = computed(() => {
  if (role.value === 'tutor' && store.map?.student?.name && store.key === `tutor:${partnerId.value}`) return store.map.student.name
  return 'Дорожная карта'
})

async function loadPartners() {
  if (role.value !== 'student') return
  partnersError.value = ''
  try {
    const items = await loadRoadmapPartners()
    // Без выбранного репетитора открываем первую карту.
    if (!route.params.tutorId && items.length) router.replace(`/roadmap/${items[0].tutor.user_id}`)
  } catch (e) {
    partnersError.value = e.message || 'Не удалось загрузить репетиторов'
  } finally {
    partnersLoaded.value = true
  }
}

onMounted(loadPartners)
watch(() => route.params.tutorId, (id) => { if (!id) loadPartners() })
</script>

<style scoped>
.rm-crumb { display: inline-flex; align-items: center; gap: 6px; margin-bottom: 8px; font-size: 13.5px; color: var(--muted); }
.rm-crumb:hover { color: var(--text); text-decoration: none; }
.rm-crumb :deep(.ui-icon) { width: 15px; height: 15px; }
.rm-partners { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 24px; }
.rm-partner {
  display: inline-flex; align-items: center; gap: 8px; height: 34px; padding: 0 12px 0 5px; border: 1px solid var(--line-strong);
  border-radius: 999px; color: var(--text); font-size: 13.5px;
}
.rm-partner:hover { border-color: var(--accent); text-decoration: none; }
.rm-partner small { color: var(--muted); font-variant-numeric: tabular-nums; }
.rm-partner[aria-current='page'] { border-color: var(--accent); background: var(--accent-soft); }
</style>
