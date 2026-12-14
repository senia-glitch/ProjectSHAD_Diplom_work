<template>
  <AdminShell title="Настройки" lead="Глобальные настройки платформы: действуют для всех пользователей.">
    <section class="panel stack-sm">
      <h3>Совместные доски — автосохранение</h3>
      <p class="muted">Сервер записывает изменения открытых досок в базу с этим интервалом, а также когда все
        участники выходят и при штатной остановке. Если сервер упадёт, потеряются изменения не старше интервала.
        Новый интервал применяется ко всем доскам в течение минуты, перезапуск не нужен.</p>

      <div v-if="loading" class="muted">Загрузка…</div>
      <form v-else-if="settings" class="stack-sm" @submit.prevent="save" @input="error = ''">
        <label class="field">
          Интервал, минут ({{ settings.min_minutes }}–{{ settings.max_minutes }})
          <input
            v-model.number="minutes"
            type="number"
            inputmode="numeric"
            :min="settings.min_minutes"
            :max="settings.max_minutes"
            step="1"
            required
          />
        </label>
        <p class="muted small">
          <template v-if="settings.custom">
            Задано владельцем {{ formatLocalDateTime(settings.updated_at) }}. По умолчанию сервера — {{ settings.default_minutes }} мин.
          </template>
          <template v-else>Действует значение по умолчанию сервера (BOARD_AUTOSAVE_MINUTES).</template>
        </p>
        <div class="row actions">
          <button type="submit" class="btn primary" :disabled="busy || !changed">{{ busy ? 'Сохранение…' : 'Сохранить' }}</button>
          <button v-if="settings.custom" type="button" class="btn ghost" :disabled="busy" @click="reset">
            Вернуть по умолчанию ({{ settings.default_minutes }} мин)
          </button>
        </div>
      </form>
      <div v-if="error" class="notice error" role="alert">{{ error }}</div>
    </section>

    <section class="panel stack-sm">
      <h3>Персональные данные — оператор и политика</h3>
      <p class="muted">Реквизиты подставляются в <router-link to="/privacy">политику обработки персональных данных</router-link>
        (152-ФЗ), которую видят гости и пользователи. Действует редакция № {{ privacy?.version ?? '…' }}
        <template v-if="privacy">от {{ formatDate(privacy.edition_date) }}</template>.</p>
      <div v-if="privacy && !privacy.configured" class="notice" role="status">
        Укажите наименование оператора и почту для обращений, чтобы открыть регистрацию.
      </div>
      <div v-if="privacyLoading" class="muted">Загрузка…</div>
      <form v-else-if="privacy" class="stack-sm" @submit.prevent="savePrivacy" @input="privacyError = ''">
        <label class="field field--wide">Оператор (ФИО индивидуального предпринимателя или организация)
          <input v-model.trim="operator.name" type="text" required maxlength="300" placeholder="ИП Иванов Иван Иванович" />
        </label>
        <label class="field field--wide">ИНН / ОГРН (ОГРНИП)
          <input v-model.trim="operator.inn" type="text" maxlength="100" />
        </label>
        <label class="field field--wide">Адрес
          <input v-model.trim="operator.address" type="text" maxlength="500" />
        </label>
        <label class="field field--wide">Почта для обращений по персональным данным
          <input v-model.trim="operator.email" type="email" required maxlength="255" placeholder="pd@example.ru" />
        </label>
        <p v-if="operatorChanged" class="muted">Изменение реквизитов публикует редакцию № {{ privacy.version + 1 }}.</p>
        <label v-else class="check">
          <input v-model="newEdition" type="checkbox" />
          Выпустить новую редакцию (№ {{ privacy.version + 1 }}): все ученики и репетиторы подтвердят согласие заново
        </label>
        <div class="row actions">
          <button type="submit" class="btn primary" :disabled="privacyBusy || !privacyChanged">
            {{ privacyBusy ? 'Сохранение…' : privacyAction }}
          </button>
        </div>
      </form>
      <div v-if="privacyError" class="notice error" role="alert">{{ privacyError }}</div>
    </section>
  </AdminShell>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import AdminShell from './AdminShell.vue'
import { formatLocalDateTime } from './adminFormat.js'
import { loadBoardSettings, loadPrivacySettings, saveBoardSettings, savePrivacySettings } from '../../../logic/actions/index.js'
import { askConfirm, toast } from '../../legacy/testing/kit.js'

const settings = ref(null)
const minutes = ref(null)
const loading = ref(true)
const busy = ref(false)
const error = ref('')

const changed = computed(() => settings.value && minutes.value !== settings.value.autosave_minutes)

function apply(data) {
  settings.value = data
  minutes.value = data.autosave_minutes
}

function validMinutes() {
  const s = settings.value
  const value = minutes.value
  if (!Number.isInteger(value) || value < s.min_minutes || value > s.max_minutes) {
    error.value = `Укажите целое число минут от ${s.min_minutes} до ${s.max_minutes}.`
    return false
  }
  return true
}

async function submit(value, done) {
  busy.value = true
  error.value = ''
  try {
    apply(await saveBoardSettings(value))
    toast(done)
  } catch (e) {
    error.value = e.message || 'Не удалось сохранить настройку'
  } finally {
    busy.value = false
  }
}

function save() {
  if (validMinutes()) submit(minutes.value, `Доски сохраняются каждые ${minutes.value} мин`)
}

function reset() {
  submit(null, 'Восстановлен интервал по умолчанию')
}

// ----- Оператор персональных данных и редакция политики -----
const privacy = ref(null)
const operator = reactive({ name: '', inn: '', address: '', email: '' })
const newEdition = ref(false)
const privacyLoading = ref(true)
const privacyBusy = ref(false)
const privacyError = ref('')

const operatorChanged = computed(() => {
  const p = privacy.value
  return Boolean(p && Object.keys(operator).some((k) => operator[k] !== (p.operator[k] || '')))
})
const privacyChanged = computed(() => operatorChanged.value || newEdition.value)
// Подпись кнопки — ровно то, что произойдёт: без изменений выпускать нечего.
const privacyAction = computed(() => {
  const next = (privacy.value?.version ?? 0) + 1
  if (operatorChanged.value) return `Сохранить реквизиты и выпустить редакцию № ${next}`
  if (newEdition.value) return `Выпустить редакцию № ${next}`
  return 'Сохранить'
})

function applyPrivacy(data) {
  privacy.value = data
  Object.assign(operator, { name: '', inn: '', address: '', email: '' }, data.operator)
  newEdition.value = false
}

function formatDate(value) {
  const [y, m, d] = String(value || '').split('-')
  return d ? `${d}.${m}.${y}` : ''
}

async function savePrivacy() {
  if (operator.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(operator.email)) {
    privacyError.value = 'Некорректная почта для обращений'
    return
  }
  const ok = await askConfirm(`Выпустить редакцию № ${privacy.value.version + 1}?`,
    (operatorChanged.value ? 'Новые реквизиты попадут в политику. ' : '') +
    'Ученикам и репетиторам потребуется подтвердить согласие с новой редакцией политики.', { okText: 'Выпустить' })
  if (!ok) return
  privacyBusy.value = true
  privacyError.value = ''
  try {
    applyPrivacy(await savePrivacySettings({ ...operator }, newEdition.value))
    toast(`Выпущена редакция № ${privacy.value.version}`)
  } catch (e) {
    privacyError.value = e.message || 'Не удалось сохранить реквизиты'
  } finally {
    privacyBusy.value = false
  }
}

onMounted(async () => {
  document.title = 'Настройки · SHAD'
  const [boards, pd] = await Promise.allSettled([loadBoardSettings(), loadPrivacySettings()])
  if (boards.status === 'fulfilled') apply(boards.value)
  else error.value = boards.reason?.message || 'Не удалось загрузить настройки'
  loading.value = false
  if (pd.status === 'fulfilled') applyPrivacy(pd.value)
  else privacyError.value = pd.reason?.message || 'Не удалось загрузить реквизиты оператора'
  privacyLoading.value = false
})
</script>

<style scoped>
.panel { margin-bottom: 16px; }
.panel h3 { margin: 0; font-size: 15px; }
.field { display: flex; flex-direction: column; gap: 6px; max-width: 280px; }
.field--wide { max-width: 560px; }
.check { display: flex; gap: 8px; align-items: flex-start; font-size: 13px; }
.actions { gap: 8px; flex-wrap: wrap; }
.small { font-size: 12px; margin: 0; }
</style>
