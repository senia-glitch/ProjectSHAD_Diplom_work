<template>
  <MainLayout :is-logged-in="isLoggedIn" :role="role" @logout="handleLogout">
    <div class="register-page">
      <div class="register-card">
        <p class="auth-eyebrow">SHAD Tutoring</p>
        <h1 class="register-title">Регистрация</h1>
        <p class="auth-description">Создайте своё пространство для занятий.</p>
        <p v-if="policyLoading" role="status">Загрузка политики обработки персональных данных…</p>
        <div v-else-if="policyError" class="server-error" role="alert">{{ policyError }}</div>
        <div v-else-if="!policy.configured" class="server-error" role="status">
          Регистрация временно недоступна: оператор ещё не опубликовал реквизиты.
          <router-link to="/privacy">Политика обработки персональных данных</router-link>
        </div>
        <form v-else class="register-form" @submit.prevent="handleSubmit" novalidate>
        <div class="form-group" :class="{ 'has-error': errors.username }">
          <label for="username">Логин</label>
          <input
            id="username"
            v-model="form.username"
            type="text"
            placeholder="Введите логин"
            autocomplete="username"
            :class="{ error: errors.username }"
          />
          <span v-if="errors.username" class="field-error">{{ errors.username }}</span>
        </div>

        <div class="form-group" :class="{ 'has-error': errors.full_name }">
          <label for="full_name">ФИО</label>
          <input
            id="full_name"
            v-model="form.full_name"
            type="text"
            placeholder="Иванов Иван Иванович"
            autocomplete="name"
            :class="{ error: errors.full_name }"
          />
          <span v-if="errors.full_name" class="field-error">{{ errors.full_name }}</span>
        </div>

        <div class="form-group" :class="{ 'has-error': errors.email }">
          <label for="email">Почта</label>
          <input
            id="email"
            v-model="form.email"
            type="email"
            placeholder="Введите email"
            autocomplete="email"
            :class="{ error: errors.email }"
          />
          <span v-if="errors.email" class="field-error">{{ errors.email }}</span>
        </div>

        <div class="form-group" :class="{ 'has-error': errors.password }">
          <label for="password">Пароль</label>
          <input
            id="password"
            v-model="form.password"
            type="password"
            placeholder="Не менее 8 символов"
            autocomplete="new-password"
            :class="{ error: errors.password }"
          />
          <span v-if="errors.password" class="field-error">{{ errors.password }}</span>
        </div>

        <div class="form-group" :class="{ 'has-error': errors.confirmPassword }">
          <label for="confirmPassword">Подтвердите пароль</label>
          <input
            id="confirmPassword"
            v-model="form.confirmPassword"
            type="password"
            placeholder="Повторите пароль"
            autocomplete="new-password"
            :class="{ error: errors.confirmPassword }"
          />
          <span v-if="errors.confirmPassword" class="field-error">{{ errors.confirmPassword }}</span>
        </div>

        <div class="form-group">
          <label for="role">Роль</label>
          <select id="role" v-model="form.role" autocomplete="off">
            <option v-for="r in REGISTER_ROLES" :key="r.value" :value="r.value">{{ r.label }}</option>
          </select>
        </div>

        <div class="form-group consent-group" :class="{ 'has-error': errors.pdConsent }">
          <a href="/privacy" target="_blank" rel="noopener">Политика обработки персональных данных, редакция № {{ policy.version }}</a>
          <label class="consent-check">
            <input
              v-model="form.pdConsent"
              type="checkbox"
              :aria-invalid="!!errors.pdConsent"
              :aria-describedby="errors.pdConsent ? 'pd-consent-error' : undefined"
            />
            <span>
              Даю согласие на обработку моих персональных данных на условиях указанной редакции.
            </span>
          </label>
          <p class="field-hint">За пользователя младше 14 лет согласие даёт родитель или законный представитель.</p>
          <span v-if="errors.pdConsent" id="pd-consent-error" class="field-error">{{ errors.pdConsent }}</span>
        </div>

        <div v-if="serverError" class="server-error" role="alert">{{ serverError }}</div>
        <button type="submit" class="btn btn--primary btn--full" :disabled="loading">
          {{ loading ? 'Регистрация...' : 'Зарегистрироваться' }}
        </button>
      </form>
      <p class="register-footer">
        Уже есть аккаунт?
        <router-link to="/login">Войти</router-link>
      </p>
    </div>
  </div>
  </MainLayout>
</template>

<script setup>
import { onMounted, ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import MainLayout from '../../blocks/layout/MainLayout.vue'
import { useUser, useLogout } from '../../composables/index.js'
import { loadPrivacyPolicy, registerUser } from '../../../logic/actions/index.js'
import { REGISTER_ROLES } from '../../../logic/constants/index.js'

const router = useRouter()
const { role, isLoggedIn } = useUser()
const { handleLogout } = useLogout()
const form = reactive({
  username: '',
  full_name: '',
  email: '',
  password: '',
  confirmPassword: '',
  role: 'student',
  pdConsent: false,
})
const errors = reactive({
  username: '',
  full_name: '',
  email: '',
  password: '',
  confirmPassword: '',
  pdConsent: '',
})
const serverError = ref('')
const loading = ref(false)
const policy = ref(null)
const policyLoading = ref(true)
const policyError = ref('')

onMounted(async () => {
  try {
    policy.value = await loadPrivacyPolicy()
  } catch {
    policyError.value = 'Не удалось загрузить политику обработки персональных данных. Обновите страницу.'
  } finally {
    policyLoading.value = false
  }
})

function validate() {
  Object.keys(errors).forEach(k => errors[k] = '')
  let valid = true

  if (!form.username.trim()) {
    errors.username = 'Обязательное поле'
    valid = false
  } else if (form.username.trim().length < 3) {
    errors.username = 'Не менее 3 символов'
    valid = false
  }

  if (!form.full_name.trim()) {
    errors.full_name = 'Обязательное поле'
    valid = false
  }

  if (!form.email.trim()) {
    errors.email = 'Обязательное поле'
    valid = false
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) {
    errors.email = 'Некорректный email'
    valid = false
  }

  if (!form.password) {
    errors.password = 'Обязательное поле'
    valid = false
  } else if (form.password.length < 8) {
    errors.password = 'Не менее 8 символов'
    valid = false
  }

  if (!form.confirmPassword) {
    errors.confirmPassword = 'Обязательное поле'
    valid = false
  } else if (form.password !== form.confirmPassword) {
    errors.confirmPassword = 'Пароли не совпадают'
    valid = false
  }

  if (!form.pdConsent) {
    errors.pdConsent = 'Без согласия на обработку персональных данных зарегистрироваться нельзя'
    valid = false
  }

  return valid
}

async function handleSubmit() {
  serverError.value = ''
  if (!validate()) return

  loading.value = true
  try {
    await registerUser({
      username: form.username.trim(),
      fullName: form.full_name.trim(),
      email: form.email.trim(),
      password: form.password,
      role: form.role,
      pdConsent: form.pdConsent,
      policyVersion: policy.value.version,
    })
    router.push('/')
  } catch (err) {
    serverError.value = err.message || 'Ошибка сервера'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.register-page {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 60vh;
}
.register-card {
  width: 100%;
  max-width: 400px;
  padding: var(--spacing-8);
  background: var(--color-white);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-md);
  border: 1px solid var(--color-gray-200);
}
.register-title {
  text-align: center;
  margin-bottom: var(--spacing-6);
  font-size: 20px;
  font-weight: 700;
  color: var(--color-primary);
}
.register-form {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-4);
}
.register-footer {
  text-align: center;
  margin-top: var(--spacing-4);
  font-size: 13px;
  color: var(--color-gray-600);
}

.register-page { padding: 24px 0; }
.register-card { max-width: 640px; box-shadow: none; padding: 32px; }
.register-title { text-align: left; font-size: 28px; font-weight: 600; margin-bottom: 8px; letter-spacing: -.02em; }
.auth-eyebrow { color: var(--accent); text-transform: uppercase; font-size: 10px; font-weight: 600; letter-spacing: .12em; margin-bottom: 16px; }
.auth-description { color: var(--muted); font-size: 13px; margin-bottom: 24px; }
.register-footer { border-top: 1px solid var(--line); padding-top: 16px; margin-top: 24px; }
@media (max-width: 600px) { .register-card { padding: 24px; } .register-page { padding: 0; } }
.register-form { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }
.register-form > .server-error, .register-form > button, .register-form > .consent-group { grid-column: 1 / -1; }
.consent-check { display: flex; gap: 10px; align-items: flex-start; font-weight: 400; font-size: 13px; line-height: 1.5; cursor: pointer; }
.consent-check input { width: 16px; height: 16px; margin-top: 2px; flex: none; }
@media (max-width: 600px) { .register-form { grid-template-columns: minmax(0, 1fr); } }
</style>
