<template>
  <div v-if="open" class="modal-overlay consent-overlay">
    <div class="modal consent" role="dialog" aria-modal="true" aria-labelledby="consent-title" aria-describedby="consent-text">
      <h2 id="consent-title" class="modal-title">{{ status.accepted_version ? 'Обновилась политика обработки данных' : 'Согласие на обработку персональных данных' }}</h2>
      <p id="consent-text" class="consent-text">
        <template v-if="status.accepted_version">
          Вышла редакция № {{ status.current_version }} политики обработки персональных данных. Чтобы продолжить работу,
          ознакомьтесь с ней и подтвердите согласие.
        </template>
        <template v-else>
          Чтобы продолжить работу на платформе, ознакомьтесь с политикой обработки персональных данных и подтвердите
          согласие на обработку ваших данных. Если вам нет 14 лет, согласие даёт родитель или законный представитель.
        </template>
      </p>
      <p class="consent-text">
        <a href="/privacy" target="_blank" rel="noopener">Открыть политику в новой вкладке</a>
      </p>
      <p class="consent-hint">Не согласны — <router-link to="/profile">удалите аккаунт в профиле</router-link>: это и есть отзыв согласия.</p>
      <div v-if="error" class="server-error" role="alert">{{ error }}</div>
      <div class="modal-actions">
        <button type="button" class="btn btn--gry" :disabled="busy" @click="emit('logout')">Выйти</button>
        <button ref="acceptBtn" type="button" class="btn btn--primary" :disabled="busy" @click="acceptAndReload">
          {{ busy ? 'Сохранение…' : 'Принимаю' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
// Повторное согласие с действующей редакцией политики (152-ФЗ). На страницах политики
// и профиля окно не показывается: там можно прочитать текст или удалить аккаунт.
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useConsent, useUser } from '../../composables/index.js'

const emit = defineEmits(['logout'])
const route = useRoute()
const { userId, role } = useUser()
const { status, busy, error, check, accept } = useConsent()
const acceptBtn = ref(null)

// Пока согласия не было, сервер отклонял запросы страницы: после согласия загружаем её заново.
async function acceptAndReload() {
  await accept()
  if (status.value && !status.value.required) window.location.reload()
}
const FREE_PATHS = ['/privacy', '/profile']

const open = computed(() => Boolean(status.value?.required) && !FREE_PATHS.includes(route.path))

watch([userId, role], ([id, r]) => { check(id, r) }, { immediate: true })
watch(open, async (value) => {
  if (value) {
    await nextTick()
    acceptBtn.value?.focus()
  }
}, { immediate: true })
</script>

<style scoped>
.consent { width: min(520px, calc(100vw - 32px)); }
.consent-text { margin: 0 0 12px; line-height: 1.5; }
.consent-hint { margin: 0 0 12px; font-size: 13px; color: var(--muted); }
</style>
