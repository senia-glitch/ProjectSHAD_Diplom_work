<template>
  <MainLayout :is-logged-in="isLoggedIn" :role="role" @logout="handleLogout">
    <div class="login-page">
      <div class="login-card">
        <p class="auth-eyebrow">SHAD Tutoring</p>
        <h1 class="login-title">Восстановление пароля</h1>
        <template v-if="sent">
          <p class="auth-description" role="status">
            Если учётная запись с таким логином или почтой есть, мы отправили на её почту письмо со ссылкой.
            Ссылка действует 1 час. Письмо может попасть в «Спам».
          </p>
          <router-link to="/login" class="btn btn--primary btn--full">Ко входу</router-link>
        </template>
        <template v-else-if="available === false">
          <p class="auth-description">
            Восстановление пароля по почте на этом сайте не настроено. Обратитесь к своему репетитору
            или администратору платформы.
          </p>
          <router-link to="/login" class="btn btn--primary btn--full">Ко входу</router-link>
        </template>
        <form v-else class="login-form" @submit.prevent="handleSubmit" novalidate>
          <p class="auth-description">Укажите логин или почту, которую вводили при регистрации, — пришлём ссылку для нового пароля.</p>
          <div class="form-group" :class="{ 'has-error': error }">
            <label for="reset-login">Логин или почта</label>
            <input id="reset-login" v-model="login" type="text" autocomplete="username"
                   placeholder="Логин или адрес почты" :class="{ error }" @input="error = ''" />
            <span v-if="error" class="field-error">{{ error }}</span>
          </div>
          <div v-if="serverError" class="server-error" role="alert">{{ serverError }}</div>
          <button type="submit" class="btn btn--primary btn--full" :disabled="loading || available === null">
            {{ loading ? 'Отправляем...' : 'Отправить ссылку' }}
          </button>
        </form>
        <p class="login-footer">
          Вспомнили пароль?
          <router-link to="/login">Войти</router-link>
        </p>
      </div>
    </div>
  </MainLayout>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import MainLayout from '../../blocks/layout/MainLayout.vue'
import { useUser, useLogout } from '../../composables/index.js'
import { passwordResetAvailable, requestPasswordReset } from '../../../logic/actions/index.js'

const { role, isLoggedIn } = useUser()
const { handleLogout } = useLogout()

const login = ref('')
const error = ref('')
const serverError = ref('')
const loading = ref(false)
const sent = ref(false)
const available = ref(null)

onMounted(async () => { available.value = await passwordResetAvailable() })

async function handleSubmit() {
  serverError.value = ''
  if (!login.value.trim()) { error.value = 'Обязательное поле'; return }
  loading.value = true
  try {
    await requestPasswordReset(login.value)
    sent.value = true
  } catch (err) {
    serverError.value = err.message || 'Ошибка сервера'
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
