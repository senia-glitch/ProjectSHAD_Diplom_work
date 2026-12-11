<template>
  <MainLayout :is-logged-in="isLoggedIn" :role="role" @logout="handleLogout">
    <PublicPage title="Страница не найдена" subtitle="Такого адреса на сайте нет: возможно, ссылка устарела или в ней опечатка.">
      <section class="card">
        <p class="placeholder">Адрес: <code>{{ route.fullPath }}</code></p>
        <div class="actions">
          <router-link class="btn btn--pri" to="/">На главную</router-link>
          <button type="button" class="btn btn--gry" @click="router.back()">Назад</button>
        </div>
      </section>
    </PublicPage>
  </MainLayout>
</template>

<script setup>
// Любой неизвестный адрес: вместо пустого экрана — понятное сообщение и путь обратно.
import { useRoute, useRouter } from 'vue-router'
import MainLayout from '../../blocks/layout/MainLayout.vue'
import PublicPage from '../../blocks/public/PublicPage.vue'
import { useUser, useLogout } from '../../composables/index.js'

const route = useRoute()
const router = useRouter()
const { role, isLoggedIn } = useUser()
const { handleLogout } = useLogout()
</script>

<style scoped>
.card {
  background: var(--color-white);
  border: 1px solid var(--color-gray-200);
  border-radius: var(--radius-lg, 12px);
  padding: 20px 24px;
}
.placeholder { font-size: 14px; color: var(--color-gray-600); line-height: 1.5; margin: 0 0 16px; word-break: break-all; }
.actions { display: flex; gap: 8px; flex-wrap: wrap; }
</style>
