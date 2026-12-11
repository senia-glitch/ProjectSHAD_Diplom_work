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
  </AdminShell>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import AdminShell from './AdminShell.vue'
import { formatLocalDateTime } from './adminFormat.js'
import { loadBoardSettings, saveBoardSettings } from '../../../logic/actions/index.js'
import { toast } from '../../legacy/testing/kit.js'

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

onMounted(async () => {
  document.title = 'Настройки · SHAD'
  try {
    apply(await loadBoardSettings())
  } catch (e) {
    error.value = e.message || 'Не удалось загрузить настройки'
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.panel { margin-bottom: 16px; }
.panel h3 { margin: 0; font-size: 15px; }
.field { display: flex; flex-direction: column; gap: 6px; max-width: 280px; }
.actions { gap: 8px; flex-wrap: wrap; }
.small { font-size: 12px; margin: 0; }
</style>
