<template>
  <MainLayout :is-logged-in="isLoggedIn" :role="role" @logout="handleLogout">
    <div class="login-page">
      <div class="login-card">
        <p class="auth-eyebrow">SHAD Tutoring</p>
        <h1 class="login-title">Новый пароль</h1>
        <template v-if="done">
          <p class="auth-description" role="status">Пароль изменён. Все прежние сеансы завершены — войдите с новым паролем.</p>
          <router-link to="/login" class="btn btn--primary btn--full">Войти</router-link>
        </template>
        <template v-else-if="!token">
          <p class="auth-description">Ссылка неполная. Откройте её из письма целиком или запросите восстановление ещё раз.</p>
          <router-link to="/forgot-password" class="btn btn--primary btn--full">Запросить ссылку</router-link>
        </template>
        <form v-else class="login-form" @submit.prevent="handleSubmit" novalidate>
          <p class="auth-description">Придумайте новый пароль — не короче 8 символов.</p>
          <div class="form-group" :class="{ 'has-error': errors.password }">
            <label for="new-password">Новый пароль</label>
            <input id="new-password" v-model="form.password" type="password" autocomplete="new-password"
                   :class="{ error: errors.password }" @input="errors.password = ''" />
            <span v-if="errors.password" class="field-error">{{ errors.password }}</span>
          </div>
          <div class="form-group" :class="{ 'has-error': errors.confirm }">
            <label for="new-password-2">Повторите пароль</label>
            <input id="new-password-2" v-model="form.confirm" type="password" autocomplete="new-password"
                   :class="{ error: errors.confirm }" @input="errors.confirm = ''" />
            <span v-if="errors.confirm" class="field-error">{{ errors.confirm }}</span>
          </div>
          <div v-if="serverError" class="server-error" role="alert">
            {{ serverError }}
            <router-link v-if="expired" to="/forgot-password">Запросить новую ссылку</router-link>
          </div>
          <button type="submit" class="btn btn--primary btn--full" :disabled="loading">
            {{ loading ? 'Сохраняем...' : 'Сохранить пароль' }}
          </button>
        </form>
      </div>
    </div>
  </MainLayout>
</template>

<script setup>
import { reactive, ref } from 'vue'
import MainLayout from '../../blocks/layout/MainLayout.vue'
import { useUser, useLogout } from '../../composables/index.js'
import { confirmPasswordReset } from '../../../logic/actions/index.js'

const { role, isLoggedIn } = useUser()
const { handleLogout } = useLogout()

// Токен — во фрагменте ссылки (#token=…): на сервер при открытии страницы он не уходит.
// Сразу убираем его из адресной строки, чтобы он не остался в истории.
const token = new URLSearchParams(window.location.hash.slice(1)).get('token') || ''
if (token) window.history.replaceState(window.history.state, '', window.location.pathname)

const form = reactive({ password: '', confirm: '' })
const errors = reactive({ password: '', confirm: '' })
const serverError = ref('')
const expired = ref(false)
const loading = ref(false)
const done = ref(false)

function validate() {
  errors.password = !form.password ? 'Обязательное поле'
    : form.password.length < 8 ? 'Не менее 8 символов'
    : new TextEncoder().encode(form.password).length > 72 ? 'Слишком длинный пароль' : ''
  errors.confirm = form.confirm !== form.password ? 'Пароли не совпадают' : ''
  return !errors.password && !errors.confirm
}

async function handleSubmit() {
  serverError.value = ''
  expired.value = false
  if (!validate()) return
  loading.value = true
  try {
    await confirmPasswordReset(token, form.password)
    done.value = true
  } catch (err) {
    serverError.value = err.message || 'Ошибка сервера'
    expired.value = err.status === 422
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 60vh;
}
.login-card {
  width: 100%;
  max-width: 400px;
  padding: var(--spacing-8);
  background: var(--color-white);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-md);
  border: 1px solid var(--color-gray-200);
}
.login-title {
  text-align: center;
  margin-bottom: var(--spacing-6);
  font-size: 20px;
  font-weight: 700;
  color: var(--color-primary);
}
.login-form {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-4);
}
.login-footer {
  text-align: center;
  margin-top: var(--spacing-4);
  font-size: 13px;
  color: var(--color-gray-600);
}

.login-page { padding: 24px 0; }
.login-card { max-width: 440px; box-shadow: none; padding: 32px; }
.login-title { text-align: left; font-size: 28px; font-weight: 600; margin-bottom: 8px; letter-spacing: -.02em; }
.auth-eyebrow { color: var(--accent); text-transform: uppercase; font-size: 10px; font-weight: 600; letter-spacing: .12em; margin-bottom: 16px; }
.auth-description { color: var(--muted); font-size: 13px; margin-bottom: 24px; }
.login-footer { border-top: 1px solid var(--line); padding-top: 16px; margin-top: 24px; }
@media (max-width: 600px) { .login-card { padding: 24px; } .login-page { padding: 0; } }
</style>
